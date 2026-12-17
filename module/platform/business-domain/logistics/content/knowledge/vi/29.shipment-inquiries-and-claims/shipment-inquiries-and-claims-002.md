# Phân loại hỏi hành trình, tranh chấp giao hàng và yêu cầu bồi thường

> **Trọng tâm bài học:** Phân loại riêng việc hỏi hành trình, phản đối ghi nhận giao nhận và đề nghị bồi thường theo đúng kiện, vận đơn và lần giao. **Nguyên tắc cốt lõi:** Mỗi kết luận phải có bằng chứng đúng phạm vi; sửa trạng thái giao hàng không đồng nghĩa đã giải quyết thiệt hại hay đã đối soát xong tiền thu hộ.

## Mục tiêu học tập

- Phân loại một phản ánh thành các nhánh hỏi hành trình, tranh chấp giao hàng và yêu cầu bồi thường mà không mặc định công nhận trách nhiệm.
- Xác định phạm vi đơn hàng, vận đơn, kiện hàng và lần giao cần đối chiếu cho từng nhánh.
- Thiết kế quy tắc chuyển trạng thái từ nhật ký quét, POD và bảng kê COD khi giao một phần, quét trùng hoặc cập nhật sai thứ tự.
- Tính chênh lệch thu/nộp và phân biệt khoản lệch COD với giá trị hàng, số tiền đề nghị, số được duyệt và số đã chi.
- Kiểm chứng điều kiện kết luận, đóng và mở lại từng nhánh bằng tiêu chí nghiệm thu quan sát được.

Trong nghiệp vụ logistics, cùng một câu “Tôi chưa nhận được hàng” có thể mở ra ba hướng xử lý khác nhau. Khách chỉ cần biết kiện đang ở đâu; khách phản đối trạng thái “đã giao”; hoặc khách đã xác định một thiệt hại và đề nghị bồi thường. Phân loại sai khiến bộ phận tra soát tìm nhầm bằng chứng, chuyển sai người chịu trách nhiệm và có thể đóng hồ sơ khi phần việc quan trọng vẫn chưa được giải quyết.

Bài học tập trung vào cách nhận diện và tách các yêu cầu này dựa trên đối tượng vận chuyển, sự kiện bàn giao, bằng chứng giao hàng và dòng tiền thu hộ. Các mã, đơn vị, thời hạn và chính sách trong bài đều là **giả định học tập của doanh nghiệp Hành Trình Mẫu**, áp dụng cho hàng hóa thông thường, không nguy hiểm. Chúng không thay thế hợp đồng vận chuyển, cam kết dịch vụ hay quy định pháp luật thực tế.

## 1. Ba nhóm yêu cầu và câu hỏi mà mỗi nhóm phải trả lời

| Nhóm | Khách đang cần giải quyết điều gì? | Điều kiện nhận diện | Kết quả xử lý cần có |
|---|---|---|---|
| Hỏi hành trình | “Hàng đang ở đâu, vì sao đứng trạng thái, bước tiếp theo là gì?” | Cần xác minh vị trí, chặng xử lý, thời điểm dự kiến hoặc nguyên nhân chưa có cập nhật; chưa có một khẳng định giao nhận cụ thể bị phản đối | Diễn giải hành trình đã xác thực, điểm chưa rõ, đơn vị đang kiểm tra và mốc cập nhật tiếp theo |
| Tranh chấp giao hàng | “Thông tin giao nhận hoặc thu tiền được ghi nhận có đúng không?” | Có mâu thuẫn giữa các lời khai, chứng từ, số lượng thực nhận, số tiền hoặc trạng thái nghiệp vụ | Kết luận từng nội dung tranh chấp, căn cứ, hành động sửa sai và những phần chưa đủ bằng chứng |
| Yêu cầu bồi thường | “Thiệt hại nào được xem xét và doanh nghiệp có trách nhiệm chi trả thế nào?” | Một bên đề nghị xử lý trách nhiệm tài chính đối với mất, hỏng, thiếu hoặc vi phạm được chính sách/hợp đồng bao phủ | Quyết định chấp thuận toàn bộ, một phần hoặc từ chối có căn cứ; nếu được duyệt thì theo dõi chi trả riêng |

**Không phân loại chỉ bằng từ khóa.** “Đền hàng cho tôi” có thể chứa một yêu cầu bồi thường dù chưa rõ hàng có mất hay không. “Đơn đã giao nhưng tôi chưa nhận” là tranh chấp giao hàng, không phải một câu hỏi hành trình thông thường. “Tôi chỉ hỏi khi nào giao” vẫn là hỏi hành trình dù kiện đã chậm so với dự kiến.

Tiếp nhận yêu cầu bồi thường chỉ xác nhận rằng có yêu cầu cần đánh giá. Nó không đồng nghĩa đã công nhận mất hàng, nhận lỗi hoặc duyệt số tiền khách nêu.

### Một sự cố có thể có nhiều nhánh

Khách báo đã nhận một trong hai kiện, hệ thống hiện giao đủ và khách yêu cầu bồi thường cho kiện còn lại. Cần tách ít nhất:

- Tranh chấp trạng thái/số lượng đã giao.
- Tra soát vị trí và trách nhiệm bàn giao của kiện chưa nhận.
- Yêu cầu bồi thường cho thiệt hại được khách trình bày.

Ba nhánh cùng liên kết một sự cố gốc nhưng có kết luận và điều kiện đóng riêng. Không ép toàn bộ thành “hỏi hành trình” để giải quyết nhanh; cũng không mở ba hồ sơ độc lập không liên kết rồi cùng chi trả cho một thiệt hại.

## 2. Phân loại đúng cấp đối tượng trước khi chọn nhóm yêu cầu

| Đối tượng | Ý nghĩa trong bài | Vì sao quan trọng khi tra soát? |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc giao hàng của chủ hàng; có thể được thực hiện bằng nhiều kiện và nhiều vận đơn | “Đã nhận một phần đơn” chưa cho biết kiện hoặc vận đơn nào đã hoàn thành |
| Kiện hàng | Đơn vị vật lý được đóng gói, dán mã và bàn giao | Mất, hỏng, thiếu kiện phải gắn được với mã kiện và chặng chịu trách nhiệm |
| Vận đơn | Hồ sơ dịch vụ vận chuyển liên kết người gửi, người nhận, hành trình, kiện và điều khoản liên quan | Trạng thái tổng hợp phải phản ánh đủ các kiện trong phạm vi vận đơn |
| Lần giao | Một lần thực hiện giao có mã riêng, thời gian, người thực hiện, kết quả và bằng chứng | Thất bại ở lần một không phủ định thành công ở lần hai; chứng từ lần hai không tự chứng minh lần một |
| Hồ sơ yêu cầu | Đơn vị theo dõi việc hỏi, phản đối hoặc đề nghị bồi thường | Trạng thái hồ sơ có thể khác trạng thái vận chuyển và trạng thái tiền thu hộ |

Quan hệ giữa đơn hàng, kiện và vận đơn có thể khác theo mô hình doanh nghiệp. Trong các ví dụ dưới đây, một đơn có một vận đơn với hai kiện; đây không phải quy tắc áp dụng cho mọi mạng lưới.

Khi khách chỉ cung cấp mã đơn hàng, nhân viên cần tìm các vận đơn và kiện liên quan trong phạm vi người đó được phép tra cứu, rồi xác nhận đúng phần hàng đang được hỏi. Không tự kết luận mọi kiện của đơn đều bị khiếu nại.

**Nguyên tắc xác định phạm vi:** mỗi nhánh phải chỉ rõ mã đối tượng, phần số lượng hoặc giá trị liên quan, lần giao nếu có và nội dung đang bị phản đối. Nếu chưa xác định được kiện, ghi rõ phạm vi tạm thời và yêu cầu làm rõ, không đoán mã kiện để hoàn tất biểu mẫu.

## 3. Luồng quyết định tại cửa tiếp nhận

Có thể dùng chuỗi câu hỏi ngắn sau. Mục tiêu là xác định công việc phải làm, không bắt khách hiểu thuật ngữ nội bộ.

1. **Khách đang nói về phần hàng nào?** Xác định đơn, vận đơn, kiện, số lượng và lần giao liên quan.
2. **Khách muốn biết thông tin, sửa một ghi nhận, hay đề nghị xử lý thiệt hại?** Cho phép ghi nhận nhiều mong muốn.
3. **Có ghi nhận giao nhận hoặc thu tiền bị phản đối không?** Nếu có, mở nhánh tranh chấp ngay cả khi chưa lấy được POD.
4. **Khách có yêu cầu bồi thường không?** Nếu có, tiếp nhận riêng phần thiệt hại, số tiền đề nghị và căn cứ khách có; đánh dấu thông tin còn thiếu.
5. **Cần kiểm tra chặng hoặc người giữ hàng nào?** Chọn tuyến xử lý dựa trên lần bàn giao đáng tin cậy cuối cùng và điểm mâu thuẫn đầu tiên.
6. **Có rủi ro vận hành cần ngăn tiếp diễn không?** Ví dụ kiện chưa giao nhưng đang bị loại khỏi kế hoạch giao lại do trạng thái “đã giao đủ”. Mở việc sửa vận hành song song, không chờ quyết định bồi thường.

```mermaid
flowchart TD
    A["Nhận phản ánh và xác định người được phép tra cứu"] --> B["Khoanh vùng vận đơn, kiện, lần giao và mong muốn"]
    B --> C{"Có ghi nhận giao nhận hoặc thu tiền bị phản đối?"}
    C -->|Có| D["Mở nhánh tranh chấp đúng phạm vi"]
    C -->|Không| E{"Có đề nghị bồi thường?"}
    D --> E
    E -->|Có| F["Tiếp nhận nhánh bồi thường, chưa công nhận trách nhiệm"]
    E -->|Không| G{"Cần xác minh hành trình?"}
    F --> G
    G -->|Có| H["Giao việc tra soát theo bàn giao đáng tin cậy cuối"]
    G -->|Không| I["Phân công từng việc và giữ một đầu mối phản hồi"]
    H --> I
    I --> J["Kết luận và đóng riêng từng nhánh khi đủ điều kiện"]
```

Các nhánh được chọn theo điều kiện, không phải một thang bắt buộc “hỏi → tranh chấp → bồi thường”. Một yêu cầu có thể đi thẳng vào nhóm bồi thường; một tranh chấp có thể kết thúc bằng sửa dữ liệu mà không phát sinh bồi thường.

### Bảng phân biệt các phát biểu dễ nhầm

| Phản ánh | Phân loại ban đầu | Điều chưa được phép suy ra |
|---|---|---|
| “Hai ngày chưa thấy thêm quét mã, kiện đang ở đâu?” | Hỏi hành trình; cần kiểm tra bất thường hành trình | Không có quét mới chưa chứng minh hàng đã mất |
| “Ứng dụng báo đã giao, tôi chưa nhận kiện này” | Tranh chấp giao hàng | Có POD chưa đủ để bác phản ánh trước khi kiểm tra đúng người, đúng kiện, đúng lần giao |
| “Nhận đủ hai kiện nhưng sản phẩm trong kiện bị vỡ, đề nghị bồi thường” | Yêu cầu bồi thường hư hỏng; tra soát thêm khâu đóng gói và bàn giao | Số kiện đủ không chứng minh hàng bên trong nguyên vẹn |
| “Bưu tá thu nhiều hơn số phải thu” | Tranh chấp COD, liên kết lần giao và chứng từ thu | Chưa được tự coi toàn bộ khoản chênh là tiền bồi thường |
| “Kiện bị xác nhận mất rồi, tôi gửi hồ sơ đề nghị bồi thường” | Yêu cầu bồi thường, tham chiếu kết luận tra soát | Kết luận mất không tự quyết định mức tiền hoặc người được nhận |
| “Hàng đã đến nhưng muộn, tôi muốn được bồi thường” | Tiếp nhận yêu cầu bồi thường do chậm, kiểm tra cam kết dịch vụ | Không tự hứa bồi thường nếu chưa có điều khoản áp dụng |
| “Tôi muốn đổi địa chỉ, chưa có tranh chấp hay thiệt hại” | Yêu cầu thay đổi dịch vụ, chuyển đúng quy trình ngoài ba nhóm này | Không mở bồi thường hoặc đóng nhãn tranh chấp chỉ vì khách đang gọi bộ phận khiếu nại |

## 4. Bộ bằng chứng tối thiểu cho từng loại

### 4.1. Hỏi hành trình: xác định điều đã biết và điểm còn trống

Cần ghép nhật ký quét mã với chứng từ bàn giao, không chỉ đọc trạng thái cuối trên màn hình:

- Mã kiện, vận đơn và địa điểm thực hiện từng sự kiện.
- Loại sự kiện: nhận hàng, xuất kho, nhập điểm trung chuyển, bàn giao giao nhận, giao thất bại, giao thành công hoặc nhận hoàn.
- Thời điểm nghiệp vụ phát sinh và thời điểm máy chủ tiếp nhận.
- Mã chuyến, bảng kê hoặc biên bản bàn giao; số lượng dự kiến và thực nhận.
- Đơn vị giao, đơn vị nhận, người ghi nhận và trạng thái xác thực của sự kiện.
- Kế hoạch chặng kế tiếp và các ngoại lệ đã được xác nhận.

Khi kho A có quét xuất nhưng kho B chưa có quét nhập, câu trả lời phù hợp là “đã có ghi nhận xuất tại A, đang xác minh tiếp nhận tại B”. Không tự đổi thành “đang ở B” chỉ vì theo kế hoạch xe phải đến B.

### 4.2. Tranh chấp giao hàng: làm rõ từng khẳng định mâu thuẫn

POD là bằng chứng giao hàng, có thể gồm biên nhận, chữ ký, hình ảnh, xác thực nhận hàng hoặc thông tin khác theo quy trình được phép. Giá trị của POD phụ thuộc vào khả năng gắn nó với **đúng kiện, đúng lần giao và đúng người nhận hoặc người được phép nhận thay**.

| Nội dung bị phản đối | Bằng chứng cần đối chiếu | Giới hạn cần lưu ý |
|---|---|---|
| Chưa nhận nhưng báo đã giao | POD, mã kiện, lần giao, người nhận, thông tin nhận thay được chấp thuận, lời khai các bên | Tọa độ chỉ hỗ trợ xác minh nơi ghi nhận, không tự chứng minh khách đã nhận |
| Chỉ nhận một phần | Danh sách kiện/số lượng trong lần giao, xác nhận phần nhận và phần chưa nhận, kế hoạch phần còn lại | POD cho một kiện không được suy rộng ra cả vận đơn |
| Báo giao thất bại sai lý do | Nhật ký lần giao, ghi nhận liên hệ theo quy trình, phản hồi khách và dữ liệu tuyến | Một cuộc gọi không thành công không tự chứng minh đã đến địa chỉ |
| Người nhận không đúng | Danh tính trên chứng từ, điều kiện nhận thay và bằng chứng liên quan trong phạm vi cần thiết | Không yêu cầu hoặc phát tán giấy tờ nhận dạng vượt nhu cầu xác minh |
| Hàng thiếu hoặc hỏng khi nhận | Biên bản hiện trạng, ảnh bao bì/niêm phong, số lượng, chứng từ đóng gói và từng bàn giao | Bao bì có dấu hỏng là dấu hiệu điều tra, chưa tự xác định chặng gây hỏng |
| Sai tiền COD | Số phải thu đã được phê duyệt, biên nhận của khách, ghi nhận thu thực tế, nộp tiền và bảng kê | Tiền khách đã trả, tiền nhân viên đã nộp và tiền chủ hàng đã nhận là ba mốc khác nhau |

Không xóa một bằng chứng mâu thuẫn để hồ sơ “khớp”. Phải giữ phiên bản gốc, đánh dấu phần đang bị phản đối và ghi lại căn cứ cho kết luận cuối cùng.

### 4.3. Bồi thường: nối thiệt hại với trách nhiệm và điều kiện áp dụng

Hồ sơ đánh giá cần thể hiện:

- Người đề nghị và căn cứ đại diện hoặc quyền yêu cầu đối với lô hàng.
- Kiện, mặt hàng, số lượng bị ảnh hưởng; sự kiện thiệt hại và thời điểm phát hiện.
- Giá trị thiệt hại được đề nghị cùng chứng từ hỗ trợ, tách khỏi số tiền được duyệt.
- Kết quả tra soát về mất, hỏng, thiếu hoặc chậm; những dữ kiện còn chưa chắc chắn.
- Hợp đồng, phiên bản chính sách, khai giá và điều kiện dịch vụ có liên quan.
- Các khoản đã hoàn, đã bồi thường hoặc đang được xử lý cho cùng thiệt hại.
- Thẩm quyền quyết định, căn cứ tính toán, người thụ hưởng và trạng thái chi trả.

**Giá trị hàng hóa, tiền COD, cước vận chuyển và số tiền bồi thường là các đại lượng riêng.** Ví dụ hàng có giá trị chứng từ 450.000 đồng nhưng COD còn phải thu chỉ 200.000 đồng vì khách đã thanh toán trước một phần. Không dùng 200.000 đồng làm giá trị mất hàng chỉ vì đó là con số dễ lấy từ vận đơn.

Thiếu chứng từ có thể khiến hồ sơ ở trạng thái chờ bổ sung hoặc cần căn cứ thay thế theo chính sách; không tự coi là yêu cầu gian lận. Mọi quyết định từ chối phải dựa vào điều kiện áp dụng được xác định, không chỉ vào việc nhân viên chưa tìm thấy dữ liệu.

## 5. Từ phân loại sang quy tắc chuyển trạng thái

### 5.1. Tách ba đường trạng thái

| Đường theo dõi | Ví dụ trạng thái | Điều kiện thay đổi tiêu biểu |
|---|---|---|
| Vận chuyển | Đang trung chuyển, đang giao, đã giao một phần, đã giao đủ, đang hoàn | Sự kiện vận hành hợp lệ và phạm vi kiện được xác nhận |
| Hồ sơ yêu cầu | Mới tiếp nhận, đang xác minh, chờ bổ sung, chờ quyết định, đã kết luận, đã đóng | Công việc tra soát, bằng chứng, quyết định và điều kiện đóng của từng nhánh |
| COD/bồi thường | Chưa thu, đã thu, chờ đối soát, lệch tiền; đề nghị, đã duyệt, đã chi | Chứng từ thu/nộp/chuyển tiền hoặc quyết định và chứng từ thanh toán tương ứng |

Mở tranh chấp không tự động đưa kiện từ “đã giao” về “đang giao”. Có thể gắn cờ “giao hàng đang bị tranh chấp” trong khi xác minh. Nếu chứng minh trạng thái sai, người có thẩm quyền tạo điều chỉnh có lý do và liên kết sự kiện gốc. Tương tự, duyệt bồi thường không có nghĩa tiền đã được chi hoặc hàng đã hoàn về kho.

### 5.2. Các ngoại lệ phải được quy định rõ

| Ngoại lệ | Cách phân loại và xử lý nghiệp vụ | Tiêu chí để không làm sai trạng thái |
|---|---|---|
| Giao một phần | Tách kiện đã nhận và chưa nhận; nếu khách phản đối tổng trạng thái thì mở tranh chấp | Chỉ kiện đủ bằng chứng được đánh dấu đã giao; vận đơn chưa “giao đủ” khi còn kiện chưa giao |
| Quét trùng | Giữ dấu vết nhận lại dữ liệu; kiểm tra có cùng sự kiện nguồn hay không | Cùng mã sự kiện gửi lại chỉ có một tác động đến giao nhận/COD; sự kiện khác mã nhưng tương tự được kiểm tra, không xóa tùy tiện |
| Sự kiện về sai thứ tự | So sánh thời điểm phát sinh, thời điểm tiếp nhận và chuỗi bàn giao | Sự kiện nhập kho cũ đến muộn không được tự làm lùi một lần giao hợp lệ đã xác nhận; nếu thời gian mâu thuẫn thì đưa vào kiểm tra |
| Mất kết nối thiết bị giao nhận | Phân biệt chưa có dữ liệu trên máy chủ với chưa thực hiện giao | Kết quả tạm thời được ghi rõ; chỉ tổng hợp trạng thái sau khi dữ liệu được đồng bộ và qua điều kiện kiểm tra |
| POD gắn sai kiện/lần giao | Mở tranh chấp dữ liệu giao nhận và xác minh lại phạm vi | Không lấy POD của kiện A để hợp thức hóa kiện B; điều chỉnh phải lưu liên kết trước và sau |
| Lệch COD | Tách số phải thu, số đã thu, số đã nộp và số đã chuyển chủ hàng | Không tự sửa số phải thu hoặc giá trị thiệt hại để che khoản lệch; không yêu cầu khách trả lại một khoản chưa được xác minh |

Quy tắc chống trùng phải phân biệt **lặp dữ liệu** với **lặp thao tác vật lý**. Một kiện có thể được quét nhập ở hai lần bàn giao khác nhau và cả hai đều hợp lệ. Chỉ dựa vào mã kiện và loại quét giống nhau để bỏ một bản ghi có thể làm mất bằng chứng trách nhiệm.

Đồng hồ thiết bị cũng có thể lệch. Thời điểm phát sinh hỗ trợ dựng hành trình nhưng không được dùng đơn độc để sắp lại mọi sự kiện khi có mâu thuẫn với biên bản bàn giao. Cần ghi nhận độ tin cậy và chuyển phần chưa thể quyết định cho người phụ trách.

## 6. Sản phẩm mẫu: hai kiện, giao một phần và lệch tiền nộp

### 6.1. Dữ kiện của tình huống

Đơn `DH-2902` có vận đơn `VD-2902`, gồm hai kiện hàng thông thường `K-A` và `K-B`. Hai kiện chứa hai mặt hàng riêng, mỗi kiện một mặt hàng; không có tình huống thiếu sản phẩm bên trong kiện trong ca này.

Chính sách giả định cho ca học:

- Cho phép giao từng kiện và thu COD theo phân bổ được chủ hàng phê duyệt trước lần giao.
- `K-A` phải thu 300.000 đồng; `K-B` phải thu 200.000 đồng. Tổng COD là 500.000 đồng.
- Giá trị hàng theo chứng từ của `K-B` là 450.000 đồng. Tiền COD của kiện này thấp hơn giá trị hàng do đã thanh toán trước một phần.
- Nhân viên chỉ được chốt giao thành công cho các kiện có bằng chứng phù hợp. Vận đơn giao đủ khi cả hai kiện đã hoàn thành giao hợp lệ.
- Không tự duyệt bồi thường chỉ từ một lần tra cứu không thấy kiện. Bộ phận tra soát phải kết luận tình trạng và người có thẩm quyền đánh giá trách nhiệm theo điều kiện dịch vụ giả định.

Nhật ký ngày 12/08/2026, giờ Việt Nam (UTC+7):

| Mã sự kiện | Phát sinh | Máy chủ nhận | Nội dung |
|---|---|---|---|
| `EV-01` | 08:00 | 08:01 | Kho đích quét nhập cả `K-A`, `K-B` |
| `EV-02` | 09:00 | 09:01 | Bảng kê giao nhận bàn giao cả hai kiện cho nhân viên tuyến, lần giao `LG-01` |
| `EV-03` | 10:15 | 12:00 | Thiết bị làm việc ngoại tuyến ghi nhận giao `K-A`; POD chỉ nêu `K-A`, biên nhận ghi thu 300.000 đồng |
| `EV-03` gửi lại | 10:15 | 12:02 | Gửi lại cùng mã sự kiện nguồn do chưa nhận được xác nhận đồng bộ |
| `EV-04` | 08:00 | 12:03 | Một bản ghi nhập kho của `K-B` phát sinh buổi sáng nhưng đến muộn; phải kiểm tra liên kết với `EV-01` trước khi quyết định có trùng |
| `EV-05` | 10:16 | 12:04 | Thiết bị gửi trạng thái tổng hợp “vận đơn giao đủ”, nhưng không có POD cho `K-B` |

Lúc 13:00, khách báo: “Tôi chỉ nhận `K-A`, đã trả 300.000 đồng. Tại sao vận đơn báo giao đủ? Kiện `K-B` nếu mất thì bồi thường 450.000 đồng cho tôi.” Tại thời điểm đó chưa có kết luận mất và chưa xác nhận ai có quyền nhận khoản bồi thường. Bảng kê cuối ngày ghi nhân viên chỉ nộp 280.000 đồng cho khoản thu thuộc `K-A`.

### 6.2. Phân rã yêu cầu

| Nhánh | Phạm vi | Phân loại | Việc cần thực hiện |
|---|---|---|---|
| `YC-01` | Trạng thái của `VD-2902` và kết quả `LG-01` đối với `K-B` | Tranh chấp giao đủ | Đối chiếu danh sách kiện, POD, sự kiện tổng hợp; xác minh và điều chỉnh tổng trạng thái nếu sai |
| `YC-02` | Vị trí và chuỗi bàn giao của `K-B` | Tra soát hành trình | Yêu cầu kiểm tra theo bảng kê bàn giao cho nhân viên tuyến; chưa kết luận kiện đã mất |
| `YC-03` | Thiệt hại được đề nghị cho `K-B`, 450.000 đồng | Yêu cầu bồi thường có điều kiện cần xác minh | Ghi nhận số tiền đề nghị, làm rõ người có quyền yêu cầu, chứng từ giá trị và kết luận tra soát trước quyết định |
| `NV-04` | Khoản thu/nộp của `K-A` | Ngoại lệ đối soát COD nội bộ | Đối chiếu biên nhận, xác nhận thực thu và nộp tiền; không gán lỗi thu thiếu cho khách khi khách và biên nhận đều ghi 300.000 đồng |

`YC-01`, `YC-02`, `YC-03` cùng liên kết sự cố của `K-B`. `NV-04` liên quan lần giao nhưng là nhánh tài chính riêng của `K-A`. Việc có cùng vận đơn không làm hai khoản tiền nhập thành một thiệt hại.

### 6.3. Kết luận được và chưa được từ dữ liệu hiện có

**Có thể khẳng định trong phạm vi dữ kiện:**

- Có bằng chứng riêng về việc giao `K-A`, phù hợp lời khách đã nhận kiện này. Trong ca này khách không tranh chấp POD của `K-A`.
- `EV-03` gửi lại không được làm số kiện đã giao tăng từ một lên hai, cũng không làm COD đã thu tăng từ 300.000 lên 600.000 đồng.
- Trạng thái “vận đơn giao đủ” chưa có bằng chứng cho `K-B`, cần kiểm tra và sửa theo thẩm quyền. Với dữ kiện đã xác minh chỉ `K-A` được nhận, tổng trạng thái thích hợp là “đã giao một phần”.
- Bản ghi nhập kho nhận muộn không chứng minh `K-B` đang ở kho vào 12:03. Thời điểm nhận thông điệp khác thời điểm nghiệp vụ phát sinh.
- Khoản chênh giữa biên nhận thu và bảng kê nộp của `K-A` là `300.000 − 280.000 = 20.000 đồng`. Đây là chênh lệch thu/nộp đang cần đối soát, chưa đủ căn cứ kết luận nguyên nhân hoặc quy trách nhiệm cá nhân.

**Chưa được kết luận:**

- `K-B` đã mất chỉ vì thiếu POD hoặc không có quét sau bàn giao.
- Khách còn phải trả thêm 20.000 đồng cho `K-A`.
- Bồi thường `K-B` chắc chắn bằng 200.000 đồng COD hoặc chắc chắn bằng 450.000 đồng khách đề nghị.
- Kết thúc tranh chấp trạng thái là đã hoàn tất bồi thường hay hoàn tất đối soát tiền.

Điểm kiểm tra tiếp theo của `K-B` là trách nhiệm giữ hàng sau `EV-02`: đối chiếu bảng kê, kiểm đếm trên tuyến, hàng mang về, điểm lưu giữ và chứng từ nhận lại nếu có. Người phụ trách phải xác minh nội dung bàn giao, không chỉ chuyển hồ sơ cho nhân viên có tên trên màn hình rồi mặc nhiên quy lỗi.

### 6.4. Bộ quyết định và kết quả đầu-cuối

Đây là phần diễn tiến **bổ sung giả định** của chính ca học trên, không phải kết luận suy ra chỉ từ nhật ký ban đầu. Lúc 13:30 ngày 12/08, điều phối xác minh `EV-05` đã tổng hợp sai phạm vi và người có thẩm quyền lập điều chỉnh sang giao một phần, giữ nguyên bản ghi gốc. Lúc 14:00, kiểm đếm trên tuyến tìm thấy `K-B` chưa giao; lúc 15:00, điểm giao nhận ký nhận lại kiện nguyên niêm phong bằng biên bản `BN-KB`. `EV-04` được xác minh là bản ghi khác mã của cùng lần nhập kho đã có trong `EV-01`, được liên kết là bản ghi trùng đã xác nhận, không tính thêm một lần nhận vật lý.

Ngày 13/08, lần giao mới `LG-02` giao `K-B` cho đúng người nhận theo quy trình; POD ghi riêng `K-B`, biên nhận thu 200.000 đồng và khách xác nhận kiện nguyên vẹn. Người có quyền yêu cầu đã được xác minh và xác nhận rút đề nghị bồi thường ban đầu vốn chỉ đặt ra nếu `K-B` bị mất; không còn phản ánh thiệt hại nào khác trong phạm vi ca học. Đối soát xác minh 20.000 đồng của `K-A` là phần nộp thiếu, nhận bổ sung có chứng từ; bảng kê cuối cùng ghi `K-A` nộp đủ 300.000 đồng và `K-B` nộp đủ 200.000 đồng. Việc chuyển tiền cho chủ hàng vẫn là mốc riêng, chỉ được ghi hoàn tất khi có chứng từ tương ứng.

Sản phẩm bàn giao cho vận hành là bộ quy tắc quyết định và bản kết quả sau đây:

| Quy tắc | Điều kiện được kiểm chứng | Quyết định và dấu vết bắt buộc |
|---|---|---|
| `QD-01` | Chỉ `K-A` có POD ở `LG-01`; `EV-05` xác nhận sai phạm vi | Điều chỉnh `VD-2902` thành giao một phần; lưu người duyệt, lý do, thời điểm, bản gốc và căn cứ; kết thúc phần sửa trạng thái của `YC-01` sau khi kiểm tra lại hiển thị |
| `QD-02` | `EV-03` gửi lại; `EV-04` được xác minh cùng lần nhập vật lý với `EV-01` | Giữ lịch sử tiếp nhận, chỉ tính mỗi giao dịch nghiệp vụ một lần; không tạo thêm lần giao, lần nhận hay khoản thu |
| `QD-03` | `BN-KB` xác nhận nhận lại `K-B` chưa giao | Cập nhật vị trí theo lần bàn giao mới, duy trì trạng thái chưa giao của `K-B`, phân công `LG-02`; không dùng bản ghi cũ đến muộn để suy đoán vị trí hiện tại |
| `QD-04` | POD hợp lệ của `LG-02` xác nhận `K-B` đã nhận; cả hai kiện đủ bằng chứng giao | Chốt `K-B` đã giao rồi tổng hợp vận đơn giao đủ; kết luận `YC-02` bằng lịch sử tìm thấy và giao tiếp, thông báo khách trước khi đóng |
| `QD-05` | Người có quyền yêu cầu rút yêu cầu mất hàng; đã xác nhận không còn thiệt hại được phản ánh | Ghi `YC-03` kết thúc do rút yêu cầu, tiền đã chi bằng 0; giữ số đề nghị ban đầu 450.000 đồng, không đổi thành đã duyệt hoặc xóa lịch sử |
| `QD-06` | Chứng từ bổ sung 20.000 đồng của `K-A` và bảng kê xác nhận thu/nộp khớp | Đóng ngoại lệ thu/nộp `NV-04`; không thu thêm khách, không trừ vào tiền bồi thường và không tự ghi đã chuyển chủ hàng |

**Bản kết quả cho đầu mối tra soát:** `K-A` giao hợp lệ ở `LG-01`, `K-B` giao hợp lệ ở `LG-02`, vận đơn giao đủ sau `LG-02`. `YC-01` đã sửa và kiểm chứng, `YC-02` đã tìm thấy và giao tiếp, `YC-03` kết thúc do rút yêu cầu có xác nhận; các kết quả được thông báo qua đầu mối hiện hữu. COD đã thu và đã nộp đều 500.000 đồng; phần thiếu 20.000 đồng được bù bằng giao dịch bổ sung có liên kết. Chưa có dữ kiện chuyển tiền cho chủ hàng nên không công bố hoàn tất bước đó.

**Nhánh ngoại lệ:** Nếu chỉ nhận được ảnh `K-B` trên xe nhưng chưa kiểm đếm hoặc chưa có chứng từ bàn giao, giữ `YC-02` đang xác minh và ghi rõ vị trí chưa được xác nhận. Nếu `K-B` được tìm thấy nhưng hỏng, không áp dụng `QD-05` để đóng yêu cầu vì lý do “không mất”; phải làm rõ thiệt hại mới, phạm vi người yêu cầu và quyết định xử lý theo chính sách. Nếu khách vẫn duy trì yêu cầu do chậm giao, tách nội dung đó để đánh giá điều khoản, không coi việc giao xong là tự động rút mọi yêu cầu.

### 6.5. Vì sao chọn thiết kế này?

1. **Tách nhánh nhưng liên kết sự cố:** Việc sửa trạng thái có thể hoàn tất trước việc tìm hàng hoặc đánh giá tiền. Mã nhánh và điều kiện đóng riêng ngăn một thao tác đóng kéo theo các phần chưa xử lý.
2. **Dùng kiện và lần giao làm căn cứ:** POD của `LG-01` chỉ bao phủ `K-A`; `LG-02` tạo bằng chứng mới cho `K-B`. Cách này cho phép giao một phần mà không làm POD cũ chứng minh quá phạm vi.
3. **Giữ dấu vết sự kiện và điều chỉnh:** Bản gốc, bản gửi lại và quyết định nghi trùng đều còn tra được. Kho và tuyến giao tái dựng được trách nhiệm bàn giao dù thiết bị ngoại tuyến, thay vì chỉ nhìn trạng thái mới nhất.
4. **Tách từng dòng tiền:** 20.000 đồng nộp thiếu, COD của `K-B` 200.000 đồng và đề nghị 450.000 đồng không bù trừ ngầm. Đối soát kiểm tra được tiền khách trả, nhân viên nộp và khoản bồi thường nếu có mà không thu hai lần.

## 7. Thiết kế hồ sơ và phân công xử lý

Phân loại chỉ hữu ích khi dẫn đến đúng công việc. Một hồ sơ nên tách các nhóm dữ liệu sau:

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Định danh và phạm vi | Mã sự cố gốc, mã nhánh, đơn/vận đơn/kiện, lần giao, số lượng bị ảnh hưởng |
| Mong muốn và phân loại | Nguyên văn phản ánh cần thiết, kết quả khách mong muốn, nhóm chính/phụ, mã lý do và mức độ xác nhận |
| Trình tự thời gian | Thời điểm khách phản ánh, phát sinh sự kiện, hệ thống tiếp nhận, mốc hẹn phản hồi |
| Dữ kiện và nguồn | Sự kiện quét, bảng kê, POD, biên nhận, lời khai; nguồn cung cấp và phiên bản bằng chứng |
| Chênh lệch | Số lượng dự kiến/thực nhận; tiền phải thu/đã thu/đã nộp/đã chuyển; thiệt hại đề nghị/được duyệt/đã trả |
| Thực thi | Đơn vị chủ trì, việc đang chờ, người duyệt điều chỉnh, kết luận và căn cứ đóng |

Phân biệt **phân loại**, **nguyên nhân gốc** và **trách nhiệm**. Khi tiếp nhận có thể biết đây là tranh chấp giao hàng nhưng chưa biết lỗi nằm ở giao nhận, đồng bộ thiết bị hay tổng hợp trạng thái. Không bắt nhân viên chọn “lỗi bưu tá” mới mở được hồ sơ.

### Phân công theo loại việc

- **Đầu mối chăm sóc/tra soát:** giữ liên lạc với khách, xác định phạm vi, phối hợp các nhánh và hẹn lần cập nhật tiếp theo.
- **Kho hoặc điểm trung chuyển:** kiểm đếm, kiểm tra xuất nhập, đối chiếu bảng kê và hiện trạng nhận bàn giao.
- **Điều phối giao nhận:** kiểm tra tuyến, từng lần giao, POD, hàng chưa giao và hàng mang về.
- **Đối soát COD:** xác minh nghĩa vụ thu, thực thu, nộp và chuyển tiền; đưa ra phương án xử lý chênh có chứng từ.
- **Bộ phận có thẩm quyền bồi thường:** đánh giá quyền yêu cầu, trách nhiệm, giá trị và mức duyệt. Không để người có tên trong sự cố tự duyệt kết luận tài chính của chính mình.

Doanh nghiệp có thể quy định một đầu mối chịu trách nhiệm xuyên suốt dù nhiều đơn vị cùng xử lý. Chuyển nhóm nội bộ không được làm mất ngày tiếp nhận ban đầu hoặc làm khách phải cung cấp lại toàn bộ chứng từ đã có.

### Thời hạn và mức ưu tiên

Mỗi nhóm cần tách thời hạn phản hồi ban đầu, hạn hoàn thành tra soát, hạn ra quyết định và hạn thanh toán. Nếu dùng ngày làm việc, quy tắc phải nói rõ lịch làm việc, múi giờ, sự kiện bắt đầu, điều kiện tạm dừng và cách tính lại khi có bổ sung.

Bài học không đặt một thời hạn chung cho mọi doanh nghiệp. Khi đặc tả thực tế, tránh quy tắc “chờ khách thì dừng hết thời hạn”: chỉ dừng mốc được chính sách cho phép, lưu lý do và thời gian; công việc kiểm tra kho hoặc giữ chứng cứ vẫn có thể tiếp tục.

Mức ưu tiên cũng khác phân loại. Một câu hỏi hành trình có thể cần xử lý gấp vì kiện sắp bị hoàn sai; một yêu cầu bồi thường đã đủ chứng từ có thể chờ lịch phê duyệt thông thường. Không nâng mức ưu tiên chỉ vì khách dùng từ “khiếu nại”, cũng không hạ ưu tiên vì hồ sơ đang được gắn nhãn “hỏi thông tin”.

## 8. Điều kiện kết luận, đóng và mở lại

| Nhóm | Đủ để kết luận khi nào? | Điều kiện đóng cần được đặc tả |
|---|---|---|
| Hỏi hành trình | Đã trả lời được câu hỏi trong phạm vi bằng dữ kiện xác thực hoặc đã chuyển rõ sang điều tra bất thường | Khách được cập nhật kết quả và bước tiếp; nếu còn điều tra thì có nhánh kế tiếp đang được giao, không đánh dấu mọi việc hoàn tất |
| Tranh chấp giao hàng | Mỗi nội dung bị phản đối có kết luận hoặc quyết định chưa thể kết luận, nêu rõ giới hạn bằng chứng | Điều chỉnh cần thiết đã thực hiện và kiểm tra; đã thông báo căn cứ, phần còn mở và cách đề nghị xem xét lại |
| Bồi thường | Có quyết định có thẩm quyền về trách nhiệm và mức xử lý | Nếu được duyệt, phân biệt “đã ra quyết định” với “đã chi”; đóng tài chính sau chứng từ chi trả hoặc điều kiện khác được quy định rõ |

Khách không phản hồi không tự biến POD đang mâu thuẫn thành hợp lệ. Nếu chính sách cho phép đóng hành chính sau thời gian chờ, phải giữ được kết luận nghiệp vụ hiện có, lý do đóng và đường mở lại. Không thay “chưa đủ dữ kiện” bằng “khách khiếu nại sai”.

Khi xuất hiện chứng từ mới, có thể mở lại nhánh cũ hoặc lập nhánh xem xét lại có liên kết, tùy quy trình. Lịch sử quyết định và thanh toán trước phải được giữ để tránh bồi thường trùng. Không cấm mọi yêu cầu lần hai chỉ vì đã có hồ sơ trên cùng vận đơn: thiệt hại mới hoặc kiện khác có thể cần xử lý riêng.

## 9. Quy tắc và tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây là ví dụ cho ca học, không phải mô tả chi tiết kiến trúc phần mềm.

| Mã | Điều kiện đầu vào | Kết quả phải quan sát được |
|---|---|---|
| `PL-01` | Khách phản đối “đã giao” cho một kiện xác định, chưa yêu cầu tiền | Có nhánh tranh chấp cho kiện/lần giao liên quan; không bắt nhập số tiền để tiếp nhận |
| `PL-02` | Phản ánh vừa hỏi vị trí, vừa yêu cầu bồi thường | Lưu được hai mong muốn và nhánh xử lý liên kết; tiếp nhận bồi thường chưa làm thay đổi kết luận mất hàng |
| `PL-03` | Chỉ `K-A` đủ bằng chứng giao trong vận đơn hai kiện | `K-A` đã giao; `K-B` chưa được chốt giao thành công; vận đơn không hiển thị giao đủ |
| `PL-04` | `EV-03` được gửi lại cùng mã sự kiện nguồn | Có dấu vết tiếp nhận lại nhưng số kiện giao và tiền thực thu chỉ ghi nhận một lần |
| `PL-05` | Quét nhập cũ đến sau bản ghi giao hợp lệ | Không dùng thứ tự tiếp nhận thông điệp để tự làm lùi kết quả giao; mâu thuẫn thời gian được hiển thị để kiểm tra |
| `PL-06` | Thiết bị chưa đồng bộ kết quả do mất kết nối | Không tự coi chưa có dữ liệu là giao thất bại hoặc mất hàng; sau đồng bộ vẫn kiểm tra điều kiện chứng từ và chống trùng |
| `PL-07` | Biên nhận `K-A` 300.000 đồng, nộp theo bảng kê 280.000 đồng | Hiển thị riêng khoản lệch 20.000 đồng và việc đối soát; không tăng COD khách phải trả hoặc trừ ngầm vào bồi thường `K-B` |
| `PL-08` | Khách đề nghị 450.000 đồng cho `K-B`, COD của kiện 200.000 đồng | Lưu riêng số đề nghị, COD và giá trị chứng từ; chưa có quyết định duyệt thì không ghi “đã bồi thường” |
| `PL-09` | Trạng thái giao đủ được xác nhận là sai | Chỉ người đúng thẩm quyền được điều chỉnh; giữ sự kiện gốc, lý do, người sửa, thời điểm và liên kết bằng chứng |
| `PL-10` | Đã sửa trạng thái nhưng tra soát `K-B` và đối soát COD còn mở | Có thể kết thúc phần sửa trạng thái theo quy trình, nhưng không đóng toàn bộ sự cố như đã giải quyết hết |

Khi trao đổi với vận hành, cần hỏi thêm: nếu thiếu mã sự kiện nguồn thì nhận diện nghi trùng ra sao; ai xác nhận nhận thay hợp lệ; trường hợp nào được giao một phần; ai được thay đổi phân bổ COD; kết luận mất cần bằng chứng nào; ai có quyền duyệt mức bồi thường. Những câu hỏi này quyết định hành vi kho, tuyến giao và đối soát, không chỉ quyết định các ô trên biểu mẫu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Gắn mọi câu “chưa nhận” thành hỏi hành trình | Chỉ dò từ khóa, bỏ qua việc khách phản đối trạng thái; nhánh kiểm tra POD không được giao xử lý | Hỏi rõ ghi nhận nào bị phản đối. “Đã giao nhưng chưa nhận” → tranh chấp cho đúng kiện/lần giao; bổ sung tra soát nếu chưa rõ vị trí |
| Lấy POD của một kiện để chốt cả vận đơn giao đủ | Nhầm phạm vi chứng từ với trạng thái tổng; kiện còn lại có thể bị loại khỏi kế hoạch giao tiếp | Đối chiếu danh sách kiện bắt buộc với phạm vi từng POD. Một trong hai kiện có POD → giao một phần, không giao đủ |
| Xem quét nhập đến muộn là vị trí hiện tại | Nhầm thời điểm máy chủ nhận với thời điểm thực hiện; điều phối có thể tìm nhầm kho | Hiển thị cả hai thời điểm, đối chiếu bàn giao sau đó. “Nhận lúc 12:03, phát sinh 08:00” → bằng chứng buổi sáng, không tự đảo kết quả giao hợp lệ |
| Bỏ mọi quét cùng mã kiện và loại quét | Đồng nhất lặp dữ liệu với lặp bàn giao; mất chứng cứ lần nhận vật lý thứ hai | Gửi lại cùng mã sự kiện → một tác động; khác mã → kiểm tra cùng lần bàn giao hay khác lần trước khi xác nhận trùng |
| Thấy thiếu 20.000 đồng tiền nộp thì tăng số khách phải trả | Trộn thực thu với tiền nhân viên nộp; thu khách hai lần và che khoản đối soát nội bộ | Nếu biên nhận xác nhận khách trả 300.000 đồng, bảng kê nộp 280.000 đồng → mở lệch thu/nộp 20.000 đồng; không sửa nghĩa vụ thu |
| Dùng COD làm mức duyệt bồi thường | Tiện lấy số trên vận đơn thay cho chứng từ thiệt hại; có thể chi sai hoặc thiếu | Lưu riêng COD, giá trị hàng, tiền đề nghị, tiền được duyệt và đã chi. COD 200.000 đồng không tự thành mức bồi thường cho hàng có giá trị chứng từ 450.000 đồng |
| Đóng toàn bộ sự cố ngay khi sửa trạng thái | Dùng một trạng thái chung cho tra soát, tài chính và giao hàng; việc tìm hàng hoặc chi trả bị bỏ sót | Kiểm tra điều kiện đóng từng nhánh; chỉ đóng phần sửa trạng thái nếu đã kiểm chứng, giữ các việc tra soát/COD/bồi thường còn chờ với chủ trì rõ ràng |

## Bài thực hành

### Đề bài

Phân loại từng ca độc lập sau. Với mỗi ca, nộp một bảng bốn cột: **đối tượng/phạm vi – nhánh xử lý – bằng chứng cần bổ sung – kết luận chưa được phép đưa ra**. Thực hiện thêm yêu cầu đầu ra riêng nếu đề có nêu.

1. Vận đơn có một kiện. Ba ngày chưa thêm quét sau xuất trung chuyển, khách chỉ hỏi khi nào nhận được. Chưa có bằng chứng mất, chưa yêu cầu bồi thường.
2. Vận đơn có ba kiện. POD chỉ nêu hai kiện, tổng trạng thái là giao đủ. Khách nhận hai kiện, yêu cầu tìm kiện thứ ba nhưng chưa yêu cầu tiền. Sự kiện giao hai kiện được gửi lại cùng mã nguồn; một quét nhập kho phát sinh trước lần giao đến máy chủ sau sự kiện giao. **Đầu ra thêm:** nêu trạng thái tổng phù hợp và hai quy tắc kiểm soát dữ liệu trùng/đến muộn.
3. Khách xác nhận nhận đủ kiện và đã trả đúng COD. Chủ hàng báo chưa nhận tiền chuyển về. Chưa có bảng kê chuyển tiền để kiểm tra.
4. Hàng được kết luận hỏng trong quá trình vận chuyển theo biên bản đã được các bên liên quan xác nhận. Người gửi đề nghị bồi thường 700.000 đồng, có chứng từ giá trị nhưng chưa có quyết định duyệt.
5. Sau khi hồ sơ bồi thường một kiện đã chi trả, khách phản ánh hỏng một kiện khác trong cùng vận đơn. Chưa kiểm tra phạm vi chi trả cũ. **Đầu ra thêm:** thiết kế điều kiện nhận hồ sơ và điều kiện chuyển sang xét duyệt để vừa tiếp nhận thiệt hại mới vừa ngăn chi trùng.

Không cộng tiền hoặc gộp bằng chứng của các ca với nhau.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Hỏi hành trình cho kiện cụ thể.** Kiểm tra xuất, chuyến trung chuyển, bảng kê và tiếp nhận chặng sau. Chưa được tuyên bố mất chỉ từ khoảng trống quét mã; nếu phát hiện mâu thuẫn thì bổ sung việc điều tra tương ứng.
2. **Tranh chấp giao đủ cùng việc tra soát kiện thứ ba.** Đối chiếu mã kiện trong POD và bàn giao. Chưa mở yêu cầu bồi thường thay khách nếu họ chưa đề nghị, nhưng vẫn phải xử lý phần hàng chưa xác định. Không coi ba kiện đều đã giao: trạng thái tổng là giao một phần sau khi xác minh và điều chỉnh theo thẩm quyền. Cùng mã sự kiện giao gửi lại chỉ tác động một lần, không tạo kiện thứ ba đã giao. Quét nhập cũ đến muộn không được làm lùi hai kết quả giao hợp lệ; cần so thời điểm phát sinh và chuỗi bàn giao vì thứ tự nhận thông điệp không phải thứ tự vật lý.
3. **Tra soát thanh toán COD cho chủ hàng, thuộc quy trình tài chính liên quan.** Cần kiểm tra lịch đến hạn, bảng kê thu/nộp/chuyển và chứng từ ngân hàng. Chưa đủ dữ kiện để kết luận giao nhận thu thiếu hoặc yêu cầu khách trả lần hai. Không ép ca này thành tranh chấp việc khách đã nhận hàng.
4. **Yêu cầu bồi thường hư hỏng.** Tham chiếu kết luận sự cố, kiểm tra quyền yêu cầu và điều kiện tính mức tiền. Chưa ghi 700.000 đồng là số đã duyệt hay đã trả chỉ vì có chứng từ giá trị.
5. **Tiếp nhận phản ánh thiệt hại mới, kiểm tra liên kết với hồ sơ cũ.** Đối chiếu mã kiện, phần thiệt hại và các khoản đã chi để ngăn trùng. Điều kiện nhận là lưu được phạm vi tạm thời, phản ánh và người đề nghị; thông tin thiếu được đánh dấu chờ làm rõ, không tự bác vì cùng vận đơn. Điều kiện chuyển xét duyệt là đã xác minh quyền yêu cầu, thiệt hại của kiện mới, căn cứ trách nhiệm và đối chiếu khoản chi cũ cho thấy không trùng phần thiệt hại. Nếu còn nghi trùng, giao việc đối chiếu cụ thể thay vì cho chi tiếp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tiếp nhận yêu cầu bồi thường không đồng nghĩa doanh nghiệp đã công nhận trách nhiệm và số tiền khách đề nghị?
2. Đơn hàng, vận đơn, kiện hàng và lần giao khác nhau thế nào khi một phần hàng đã được nhận?
3. Tại sao ảnh chụp hoặc tọa độ ghi nhận giao hàng không tự đủ để bác phản ánh “chưa nhận”?
4. Điều gì xảy ra nếu thiết bị ngoại tuyến gửi kết quả giao hai lần và hệ thống tính cả hai?
5. Khi một quét nhập kho cũ đến sau bằng chứng giao hợp lệ, vì sao không chỉ dùng thời điểm máy chủ nhận để đặt trạng thái mới nhất?
6. Vì sao một khoản COD đã thu đủ vẫn có thể tồn tại hồ sơ đối soát tiền đang mở?
7. Việc khách im lặng hoặc việc hàng được tìm thấy có tự làm mọi nhánh yêu cầu đủ điều kiện đóng không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Tiếp nhận chỉ ghi nhận mong muốn và phạm vi đánh giá. Quyền yêu cầu, thiệt hại, trách nhiệm, điều kiện áp dụng và mức tiền còn phải được xác minh và phê duyệt; đánh đồng hai bước sẽ tạo cam kết tài chính chưa có căn cứ.
2. Đơn hàng thể hiện nhu cầu mua bán; vận đơn là hồ sơ dịch vụ; kiện là đơn vị vật lý; lần giao là lần thực hiện có kết quả riêng. Một kiện đã nhận không chứng minh mọi kiện trong vận đơn hoặc mọi vận đơn của đơn đã hoàn tất, nên phải ghi rõ phần nhận và chưa nhận cùng lần giao tương ứng.
3. Ảnh và tọa độ có thể không xác định được kiện, lần giao hoặc người nhận được phép. Chúng hỗ trợ kiểm tra nhưng phải được nối với phạm vi POD và các bằng chứng giao nhận liên quan; không suy từ “có mặt gần địa chỉ” thành “đúng khách đã nhận”.
4. Có thể tăng sai số kiện giao, tổng tiền thu và làm vận đơn chuyển giao đủ sớm. Cần lưu lần gửi lại nhưng cùng mã sự kiện nguồn chỉ có một tác động nghiệp vụ; vẫn kiểm tra chứng từ sau đồng bộ để tránh chốt giao sai.
5. Thời điểm nhận chỉ cho biết dữ liệu vào máy chủ, không cho biết kiện vừa quay về kho. Dùng nó đơn độc sẽ làm lùi một giao hàng đã xác thực; phải kiểm tra thời điểm phát sinh, liên kết bàn giao và độ tin cậy đồng hồ thiết bị.
6. Thu từ khách, nộp về doanh nghiệp và chuyển chủ hàng là các mốc khác nhau. Biên nhận chứng minh khách đã trả không thay thế bảng kê nộp hoặc chứng từ chuyển tiền, nên khoản nộp thiếu hay chuyển chưa đến hạn phải được theo dõi riêng, không thu lại khách.
7. Không. Im lặng không giải quyết bằng chứng mâu thuẫn, còn tìm thấy hàng chưa chứng minh hàng nguyên vẹn, đã giao tiếp hoặc yêu cầu chậm giao đã được giải quyết. Đóng hành chính nếu được chính sách cho phép vẫn phải lưu lý do, phần chưa kết luận và đường mở lại; từng nhánh chỉ đóng theo điều kiện riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhánh xác định được mã vận đơn, kiện và lần giao liên quan hoặc ghi rõ phạm vi tạm thời cần làm rõ.
- [ ] Phản ánh gồm nhiều mong muốn tạo được các nhánh liên kết; tiếp nhận bồi thường không tự ghi nhận mất hàng hoặc mức tiền được duyệt.
- [ ] POD được kiểm tra đúng kiện, đúng lần giao và người nhận được phép; bằng chứng của một kiện không bao phủ kiện khác.
- [ ] Vận đơn chỉ giao đủ khi mọi kiện trong phạm vi đều có kết quả giao hợp lệ; giao một phần không làm mất kế hoạch giao phần còn lại.
- [ ] Gửi lại cùng mã sự kiện không tăng số kiện, lần bàn giao hoặc COD; sự kiện khác mã được kiểm tra trước khi xác nhận trùng.
- [ ] Mỗi sự kiện cần đối chiếu lưu riêng thời điểm phát sinh và thời điểm tiếp nhận; bản ghi cũ đến muộn không tự làm lùi kết quả giao đã xác thực.
- [ ] Mất kết nối chỉ tạo khoảng trống dữ liệu tạm thời; sau đồng bộ vẫn kiểm tra POD, phạm vi giao và tính trùng trước khi chốt.
- [ ] Bảng đối soát tách phải thu, đã thu, đã nộp và đã chuyển; khoản lệch có chủ trì và chứng từ, không tự tăng nghĩa vụ trả của khách.
- [ ] Hồ sơ tài chính tách giá trị hàng, số đề nghị, số duyệt và số đã chi; khoản chi cũ được đối chiếu theo kiện/phần thiệt hại trước quyết định mới.
- [ ] Điều chỉnh trạng thái giữ bản gốc, người duyệt, lý do, thời điểm và bằng chứng; dữ liệu POD chỉ cung cấp trong phạm vi cần thiết cho người được phép.
- [ ] Mỗi nhánh có người phụ trách, mốc phản hồi và điều kiện đóng riêng; đóng phần sửa trạng thái không đóng việc tìm hàng hoặc đối soát còn mở.
- [ ] Kết luận và cách đề nghị xem xét lại được thông báo; chứng từ mới có đường mở lại liên kết lịch sử để không bỏ thiệt hại mới hoặc chi trùng.

## Kết luận

Phân loại tốt bắt đầu từ hai việc: xác định đúng phần hàng đang được nói tới và tách điều khách muốn biết, điều khách phản đối, điều khách đề nghị bồi thường. Sau đó nối từng nhánh với nhật ký quét, POD, bảng kê bàn giao và COD phù hợp. Giữ riêng trạng thái vận chuyển, hồ sơ và tiền giúp xử lý giao một phần, dữ liệu trùng hoặc đến muộn mà không làm sai trách nhiệm hay hứa sai mức bồi thường.

## Tài liệu tham khảo

Các trang chính thức dưới đây là điểm tra cứu tên tiêu chuẩn và chủ đề tương ứng. Điều kiện bồi thường, thời hạn và thẩm quyền của một dịch vụ thực tế phải được đối chiếu với hợp đồng, chính sách và quy định áp dụng; không lấy chính sách giả định của ca học làm điều khoản của các nguồn này.

- [ISO — ISO 10002:2018, Quality management — Customer satisfaction — Guidelines for complaints handling in organizations](https://www.iso.org/): Tra cứu hướng dẫn tiếp nhận, theo dõi, đánh giá và phản hồi khiếu nại; dùng để rà cách kết luận từng nhánh và xem xét lại, không để suy ra mức bồi thường logistics.
- [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/): Tra cứu cách mô tả sự kiện truy xuất nguồn gốc, đối tượng, địa điểm và thời điểm sự kiện; hỗ trợ phân biệt sự kiện vận hành với bản ghi đến muộn khi dựng hành trình phục vụ tranh chấp.
- [Universal Postal Union — Universal Postal Convention và Convention Manual](https://www.upu.int/): Tra cứu nội dung inquiries, liability và indemnities trong phạm vi dịch vụ bưu chính quốc tế; tham chiếu cách tách tra soát và trách nhiệm bồi thường, không mặc định áp dụng cho mọi hợp đồng giao nhận nội địa.
