# Xử lý kiện không đọc được mã hoặc không tìm thấy thông tin

> **Trọng tâm bài học:** Tách kiện chưa nhận diện an toàn khỏi luồng chia chọn, duy trì bằng chứng giữ hàng rồi chỉ trả luồng khi đã xác minh đúng kiện và đủ điều kiện đi tiếp. **Nguyên tắc cốt lõi:** Không dùng lỗi tra cứu làm bằng chứng kiện không tồn tại; mọi liên kết danh tính, cấp lại nhãn và bàn giao đều phải truy vết được, không làm phát sinh lần giao hay tiền COD giả.

## Mục tiêu học tập

- Phân loại lỗi không đọc được mã, không tìm thấy bản ghi, không tra cứu được và xung đột danh tính để chọn đúng nhánh xử lý.
- Thiết kế hồ sơ ngoại lệ gắn với một kiện vật lý, người chịu trách nhiệm và vị trí giữ, kể cả khi chưa biết mã chính thức.
- Xác lập điều kiện xác minh danh tính, cấp lại nhãn, kiểm tra tuyến và đóng hồ sơ sau bàn giao.
- Kiểm chứng quy tắc chống tác động lặp khi quét trùng, nhận sự kiện muộn hoặc khôi phục sau mất kết nối.
- Đối chiếu nhật ký quét, bảng kê và bằng chứng giao nhận để không báo đủ kiện, tăng lần giao hoặc ghi thu COD sai khi chỉ một phần hàng được đi tiếp.

Tại hub, một kiện hàng có thể đã nằm trước mắt nhân viên nhưng hệ thống vẫn chưa xác định được đó là kiện nào, thuộc vận đơn nào và được phép đi đâu. Nếu nhân viên đoán tuyến theo địa chỉ còn nhìn thấy, dán một mã mới cho nhanh hoặc quét mã của kiện bên cạnh, hàng có thể tiếp tục chạy nhưng dấu vết trách nhiệm đã bị sai. Sai sót thường chỉ lộ ra ở hub tiếp theo, khi giao thiếu kiện hoặc khi đối soát thu hộ.

Bài học này phân tích cách thiết kế nghiệp vụ đưa một kiện ra khỏi luồng chia chọn khi chưa đủ căn cứ nhận diện, giữ được hàng và bằng chứng bàn giao, rồi đưa kiện trở lại đúng luồng sau khi xử lý. Phạm vi là hàng hóa thông thường, từ lúc phát hiện ngoại lệ tại hub đến lúc bàn giao trở lại chia chọn hoặc chuyển trách nhiệm điều tra có kiểm soát. Các tên trạng thái, mã sự kiện và mốc thời gian dưới đây là mô hình minh họa cần thống nhất với đơn vị vận hành, không phải quy định dùng chung cho mọi doanh nghiệp.

## 1. Phân biệt không đọc được mã với không tìm thấy thông tin

Hai hiện tượng có thể tạo cùng một thông báo trên màn hình nhưng cần hướng xử lý khác nhau.

| Hiện tượng | Điều đã biết | Khả năng cần kiểm tra | Điều không được suy ra ngay |
|---|---|---|---|
| Máy quét không trả về chuỗi mã | Có kiện vật lý tại điểm quét | Tem nhòe, rách, che khuất, phản sáng; sai loại mã; đầu đọc hoặc vị trí quét có vấn đề | Kiện không có trong hệ thống |
| Đọc được chuỗi nhưng hệ thống báo sai định dạng | Có dữ liệu thô từ thiết bị | Quét nhầm mã sản phẩm, mã trên bao bì cũ; mã chưa được hỗ trợ; dữ liệu nhập sai | Kiện thuộc vận đơn gần giống nhất |
| Định dạng hợp lệ nhưng không có bản ghi | Có mã ứng viên | Chưa nhận dữ liệu từ nơi gửi; mã chưa được liên kết; sai không gian mã; dữ liệu chưa đồng bộ | Có quyền tạo vận đơn mới cho kiện |
| Dịch vụ tra cứu lỗi hoặc mất kết nối | Chưa có kết quả tra cứu đáng tin cậy | Lỗi mạng, quá thời gian chờ, dịch vụ hoặc bộ nhớ dữ liệu cục bộ chưa cập nhật | Không tồn tại bản ghi |
| Có nhiều bản ghi hoặc dữ liệu xung đột | Mã chưa xác định duy nhất một kiện | Dán trùng tem, dùng lại mã, liên kết sai, nhiều đơn vị dùng cùng chuỗi mã | Có thể chọn bản ghi mới nhất để chạy hàng |
| Tìm được bản ghi nhưng thiếu thông tin chia chọn | Đã có một mức nhận diện | Chưa có tuyến hợp lệ, thiếu điểm đến, vận đơn đang bị giữ | Kiện được phép xuất khỏi hub |

Cần tách kết quả `NOT_FOUND` khỏi `LOOKUP_UNAVAILABLE`. Kết quả đầu có nghĩa là một nguồn được chỉ định đã trả lời không có bản ghi tại thời điểm tra cứu; kết quả sau có nghĩa là chưa biết. Một màn hình gộp cả hai thành “không có đơn” dễ khiến nhân viên nhập lại đơn hoặc chuyển hàng nhầm.

Cũng cần tách **nhận diện** khỏi **đủ điều kiện chia chọn**. Nhận diện được kiện không làm mất hiệu lực của lệnh giữ, lệnh chuyển hướng hoặc yêu cầu xử lý nhãn sai.

## 2. Các đối tượng cần theo dõi riêng

### Đơn hàng, kiện hàng, vận đơn và lần giao

- **Đơn hàng** thể hiện yêu cầu mua bán hoặc sử dụng dịch vụ. Một đơn có thể được đóng thành nhiều kiện.
- **Kiện hàng** là đơn vị vật lý được quét, lưu vị trí và bàn giao tại hub. Ngoại lệ nhãn phải được gắn với đúng kiện vật lý, không chỉ với đơn hàng.
- **Vận đơn** là hồ sơ vận chuyển và định danh nghiệp vụ theo mô hình của doanh nghiệp. Có hệ thống quản lý một vận đơn cho một kiện, có hệ thống cho phép nhiều kiện; phải ghi rõ mô hình đang dùng.
- **Lần giao** là một lần thực hiện giao nhận ở chặng giao cuối. Sự cố đọc mã tại hub không phải là lần giao thất bại và không được tự làm tăng số lần giao.

Ví dụ: đơn `DH-730` có hai kiện `K-730-1`, `K-730-2` cùng vận đơn `VD-730`. Kiện thứ nhất đọc mã được và đủ điều kiện đi tiếp. Kiện thứ hai mất tem và được giữ tại khu ngoại lệ. Không được ghi rằng cả vận đơn đã hoàn tất xử lý tại hub nếu quy tắc hoàn tất đòi hỏi đủ hai kiện. Nếu cho phép tách chuyến, trạng thái tổng hợp phải thể hiện đã chuyển một phần, còn một kiện đang giữ, thay vì giả định hai kiện luôn đi cùng nhau.

### Mã tạm của hồ sơ ngoại lệ

Khi chưa biết mã kiện, hub vẫn phải quản lý được vật thể đang giữ. Có thể phát hành mã tạm nội bộ, ví dụ `EX-HB02-0186`, để liên kết:

- Một kiện vật lý đang được giữ và vị trí lưu giữ cụ thể.
- Thời điểm, người phát hiện, nguồn hàng đến và bằng chứng hiện có.
- Các lần tra cứu, liên hệ xác minh và kết quả xử lý.
- Mã kiện chính thức sau khi liên kết được xác nhận.

Mã tạm là mã truy vết ngoại lệ, **không phải vận đơn mới**, không xác nhận người gửi, người nhận, tuyến giao hay số tiền COD. Mã cần được thể hiện sao cho không bị hệ thống chia chọn hiểu là mã có quyền định tuyến. Việc liên kết mã tạm với mã chính thức phải giữ lại lịch sử, không xóa hồ sơ cũ.

Nếu một hồ sơ ngoại lệ được phát hiện trùng với hồ sơ đã mở cho chính kiện đó, cần hợp nhất theo quy trình có dấu vết. Ngược lại, hai kiện vật lý khác nhau cùng mang một mã phải được quản lý bằng hai hồ sơ ngoại lệ riêng cho đến khi xử lý xung đột, không gộp chỉ vì chuỗi mã giống nhau.

## 3. Nguyên tắc kiểm soát luồng hàng

### Giữ hàng không đồng nghĩa với bỏ hàng khỏi tầm kiểm soát

Ngay khi không thể nhận diện an toàn, kiện phải rời luồng chia chọn tự động hoặc luồng xuất tiếp theo để vào điểm kiểm tra được chỉ định. Tuy nhiên, trách nhiệm vật lý vẫn phải liên tục:

1. Ghi nhận điểm phát hiện và nhân viên đang giữ kiện.
2. Gắn nhận diện tạm nếu chưa có định danh duy nhất dùng được.
3. Xác nhận nhận vào vị trí ngoại lệ, không chỉ ghi “đã chuyển khu xử lý”.
4. Khi đổi người hoặc đổi vị trí, ghi nhận bên giao, bên nhận và thời điểm theo quy trình bàn giao.

Nếu chưa nhận diện được kiện, sự kiện tiếp nhận được ghi trên hồ sơ ngoại lệ và bằng chứng nguồn hàng. Không phát sinh sự kiện đến hub trên một vận đơn được đoán từ địa chỉ hoặc tên người nhận.

### Những việc không được dùng để giải phóng kiện

- Dùng mã của kiện khác để vượt qua bước quét.
- Thay ký tự không rõ bằng ký tự có hình dạng gần giống rồi coi kết quả tra cứu đầu tiên là đúng.
- Ghép kiện chỉ vì tên, số điện thoại hoặc địa chỉ giống một đơn đang mở.
- Tạo đơn hoặc vận đơn mới để làm cho bảng chia chọn không còn báo lỗi.
- Đổi trạng thái thành đã xuất hub trước khi có bàn giao thực tế.
- Tự quyết định hoàn hàng hoặc hủy hàng chỉ vì quá thời gian xử lý ngoại lệ.

Địa chỉ, khối lượng, ảnh bao bì, dấu hiệu từ bao/túi đến hub có thể hỗ trợ điều tra, nhưng riêng từng yếu tố thường không chứng minh duy nhất danh tính kiện. Mức bằng chứng đủ để liên kết và thẩm quyền duyệt phải được quy định trước.

## 4. Luồng xử lý nghiệp vụ tại hub

```mermaid
flowchart TD
    A[Phát hiện lỗi quét hoặc tra cứu] --> B[Tách kiện khỏi luồng chia chọn]
    B --> C[Ghi hồ sơ ngoại lệ và nhận giữ vật lý]
    C --> D[Thử nhận diện theo phương án được phép]
    D --> E{Đọc được mã ứng viên?}
    E -->|Không| F[Đối chiếu nguồn đến và chứng cứ liên quan]
    E -->|Có| G[Tra cứu đúng nguồn và không gian mã]
    G --> H{Kết quả tra cứu}
    H -->|Chưa thể tra cứu| I[Giữ kiện và chờ xử lý điều kiện còn thiếu]
    H -->|Không có bản ghi| F
    H -->|Nhiều hoặc xung đột| J[Giữ kiện và xử lý xung đột danh tính]
    H -->|Một kết quả| K[Kiểm tra bằng chứng gắn đúng kiện]
    F --> L{Đủ bằng chứng liên kết?}
    L -->|Chưa| I
    L -->|Có| K
    K --> M{Đủ bằng chứng xác nhận đúng kiện?}
    M -->|Chưa| I
    M -->|Có| N[Xác nhận liên kết và thay nhãn nếu cần]
    N --> O[Quét kiểm tra nhãn và tra lại tuyến hiện hành]
    O --> R{Nhãn đạt và đủ điều kiện đi tiếp?}
    R -->|Chưa| I
    R -->|Có| P[Bàn giao về chia chọn có xác nhận]
    P --> Q[Đóng xử lý ngoại lệ tại hub]
```

### Bước 1: Phát hiện và nhận giữ

Nhân viên ghi lý do sát thực tế: không đọc được tem, mã sai định dạng, tra cứu không có bản ghi, lỗi tra cứu hoặc xung đột dữ liệu. Ghi cả đầu đọc hoặc điểm quét để có thể nhận biết lỗi tập trung vào một thiết bị.

Chụp phần nhãn và bao bì cần thiết theo chính sách dữ liệu của doanh nghiệp, không thu thập dư thông tin cá nhân. Không mở kiện chỉ để tìm mã nếu quy trình không cho phép. Khi ngoại lệ nằm trong bao/túi hoặc lồng hàng, lưu liên kết với mã đơn vị chứa và bảng kê đến; liên kết này là dấu vết nguồn gốc, chưa tự chứng minh kiện thuộc dòng nào trên bảng kê.

### Bước 2: Thử đọc lại có giới hạn

Quy trình có thể cho phép đổi góc quét, dùng đầu đọc khác hoặc nhập bằng tay phần mã nhìn rõ. Cần định nghĩa giới hạn để nhân viên không thử lặp vô hạn trong khi hàng ùn tại băng chuyền. Một phương án minh họa là thử lại tại điểm kiểm tra tối đa hai lần bằng phương án khác nhau, sau đó chuyển sang xác minh ngoại lệ; con số thực tế phải theo năng lực vận hành.

Khi nhập tay, lưu phương thức nhập và mã gốc quan sát được. Nếu hệ thống chuẩn hóa khoảng trắng hoặc tiền tố, phải theo quy tắc định dạng đã thống nhất và giữ được dữ liệu trước chuẩn hóa. Không tự sửa `O` thành `0`, bỏ số đầu hoặc cắt ký tự để ép khớp một bản ghi.

### Bước 3: Tra cứu và đối chiếu

Tra cứu phải đúng loại mã và nguồn dữ liệu. Một chuỗi mã trên tem của đối tác có thể khác mã kiện nội bộ; chỉ được ánh xạ qua quan hệ đã được kiểm chứng. Hệ thống cần cho biết kết quả đến từ nguồn nào và được xác nhận lúc nào, đặc biệt khi dùng dữ liệu lưu cục bộ.

Với bản ghi ứng viên, đối chiếu bằng chứng gắn với kiện đang giữ: nhãn còn lại, mã phụ được công nhận, hồ sơ tiếp nhận, bảng kê nguồn đến và xác nhận từ đơn vị có trách nhiệm. Nếu có hai ứng viên cùng phù hợp hoặc bằng chứng mâu thuẫn, vẫn giữ kiện. “Chỉ tìm ra một kết quả” không đủ nếu mã đã được nhập bằng cách đoán.

### Bước 4: Giải quyết nguyên nhân

| Nguyên nhân đã xác minh | Hướng xử lý | Bằng chứng trước khi chuyển bước |
|---|---|---|
| Tem hỏng nhưng danh tính duy nhất đã được xác nhận | Cấp lại nhãn đúng kiện | Liên kết mã tạm, mã chính thức, bằng chứng và người duyệt nếu quy trình yêu cầu |
| Dữ liệu nguồn chưa đến hub | Đơn vị sở hữu dữ liệu hoàn tất truyền/ghi nhận đúng hồ sơ | Bản ghi tra cứu được từ nguồn có thẩm quyền; không chỉ là ảnh chụp màn hình của một bản nháp |
| Quét nhầm mã trên bao bì | Nhận diện lại theo nhãn vận chuyển hợp lệ | Kết quả đối chiếu cho thấy mã đúng gắn với kiện vật lý |
| Lỗi dịch vụ tra cứu | Khôi phục hoặc dùng phương án dự phòng đã được phê duyệt | Kết quả tra cứu đủ tin cậy và kiểm tra lại điều kiện đi tiếp |
| Hai kiện dùng cùng mã | Điều tra và xác lập danh tính cho từng kiện | Quyết định xử lý xung đột có trách nhiệm rõ ràng; không mặc định kiện đến sau là kiện sai |
| Thiếu đích chia chọn hoặc đang có lệnh giữ | Chuyển đúng chủ sở hữu quy tắc để bổ sung/ra quyết định | Đích hiện hành hợp lệ hoặc quyết định gỡ giữ có thẩm quyền |

Hỗ trợ kỹ thuật có thể giải thích nguyên nhân tra cứu nhưng không tự xác nhận danh tính hàng thay cho chủ sở hữu nghiệp vụ. Bộ phận quản lý dữ liệu không được “sửa cho khớp” khi bằng chứng vật lý chưa rõ.

### Bước 5: Trả về luồng bình thường

Trước khi giải phóng kiện, phải đồng thời đạt ba điều kiện:

- **Đúng danh tính:** một kiện vật lý được gắn với đúng định danh chính thức theo bằng chứng được chấp nhận.
- **Đúng điều kiện đi tiếp:** không còn lệnh giữ liên quan; tuyến và đích chia chọn đủ dữ liệu, còn hiệu lực tại thời điểm xử lý.
- **Đúng bàn giao:** nhãn đọc được, vị trí và người nhận trở lại luồng chia chọn được xác nhận.

Không đóng hồ sơ chỉ vì đã in nhãn. Có thể đánh dấu “đã giải quyết danh tính, chờ bàn giao” để thể hiện công việc còn lại. Nếu hết ca trước khi bàn giao, hồ sơ vẫn mở và được chuyển người phụ trách.

## 5. Thiết kế trạng thái mà không làm sai trạng thái vận chuyển

Nên tách ba trục thay vì dùng một ô trạng thái cho mọi ý nghĩa:

| Trục theo dõi | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Xử lý ngoại lệ | Mới ghi nhận, đang xác minh, chờ dữ liệu, chờ duyệt, đã giải quyết danh tính, đã đóng | Hồ sơ đang chờ việc gì? |
| Giữ và vị trí vật lý | Chờ nhận vào khu ngoại lệ, đang giữ tại ô X, chờ bàn giao, đã bàn giao | Ai chịu trách nhiệm với kiện, ở đâu? |
| Trạng thái kiện trong vận chuyển | Chỉ cập nhật khi nhận diện và bằng chứng phù hợp | Kiện đã thực sự đi đến bước nào trên hành trình? |

Lý do như `TEM_HONG`, `CHUA_CO_DU_LIEU`, `LOI_TRA_CUU` là thuộc tính có thể thay đổi khi điều tra, không nhất thiết phải sinh một trạng thái riêng cho mỗi nguyên nhân. Giữ lịch sử thay đổi lý do để không mất dấu kết luận ban đầu.

### Bảng chuyển trạng thái minh họa

| Sự kiện | Điều kiện nghiệp vụ | Thay đổi được phép | Chặn hoặc giữ nguyên khi |
|---|---|---|---|
| Ghi nhận ngoại lệ | Có kiện thực tế và điểm phát hiện | Mở hồ sơ; ghi người đang giữ | Chỉ có thông báo lỗi, chưa xác nhận có kiện |
| Nhận vào khu ngoại lệ | Có mã hồ sơ và vị trí nhận | Xác nhận người nhận, vị trí, thời gian | Không xác nhận được bên nhận hoặc vị trí |
| Xác nhận liên kết danh tính | Bằng chứng đạt quy tắc và đúng thẩm quyền | Gắn mã kiện chính thức; lưu dấu vết phê duyệt | Còn nhiều ứng viên hoặc mã chính thức đang xung đột |
| In lại nhãn | Danh tính đã xác nhận, nhãn phù hợp phiên bản dữ liệu hiện hành | Ghi phiên bản nhãn, số bản in, người in | Chưa biết chính xác kiện hoặc có bản in đang chờ xử lý mà chưa kiểm soát |
| Cho phép trả luồng | Nhãn kiểm tra đạt; không còn điều kiện giữ; có đích hợp lệ | Chuyển sang chờ bàn giao chia chọn | Chỉ có bản ghi cũ chưa được xác nhận đủ điều kiện |
| Xác nhận bàn giao trở lại | Đúng kiện, đúng bên nhận và điểm chia chọn | Kết thúc giữ ngoại lệ; đóng xử lý tại hub | Kiện vẫn còn tại ô ngoại lệ hoặc thiếu xác nhận nhận |

Nếu xác nhận liên kết trước đây bị phát hiện sai, không ghi đè lịch sử để biến việc sai thành chưa từng xảy ra. Cần khóa đi tiếp nếu còn kiểm soát được hàng, tạo sự kiện đính chính, đánh giá các trạng thái đã bị lan truyền và giao người chịu trách nhiệm khắc phục. Nếu kiện đã bàn giao sang chặng khác, mở xử lý ở chặng đang giữ hàng thay vì sửa vị trí quá khứ thành vị trí hiện tại.

## 6. Nhật ký quét và hồ sơ bằng chứng

Một hồ sơ ngoại lệ tốt phải giúp trả lời: “Kiện nào, được giữ từ đâu, vì sao chưa đi tiếp, ai đã quyết định liên kết và đã bàn giao lại khi nào?”. Tùy hệ thống, dữ liệu có thể nằm ở nhiều bảng, nhưng quan hệ phải truy vết được.

| Nhóm dữ liệu | Nội dung cần lưu | Mục đích vận hành |
|---|---|---|
| Nhận diện hồ sơ | Mã ngoại lệ, hub, mã tạm, mã kiện chính thức nếu đã biết | Theo một vật thể từ chưa rõ danh tính đến đã xác minh |
| Sự kiện quét | Mã sự kiện duy nhất, dữ liệu đọc thô, loại mã, cách nhập | Phân biệt đọc lại, nhập tay và trùng gửi |
| Nguồn và thời gian | Người thao tác, thiết bị, điểm quét, lúc phát sinh, lúc hệ thống nhận | Điều tra thứ tự sự kiện và thời gian nằm chờ |
| Kết quả tra cứu | Nguồn tra cứu, kết quả, thời điểm tra, phiên bản dữ liệu nếu có | Phân biệt không tìm thấy với không tra được |
| Dấu vết hàng đến | Chuyến đến, đơn vị chứa, bảng kê, xác nhận nhận hàng | Khoanh vùng đầu mối xác minh |
| Quản lý vật lý | Vị trí hiện tại, các lần đổi ô, bên giao và bên nhận | Kiểm kê và chuyển trách nhiệm qua ca |
| Bằng chứng xác minh | Tham chiếu ảnh cần thiết, chứng từ, nội dung xác nhận có nguồn gốc | Giải thích vì sao chọn một danh tính |
| Quyết định xử lý | Người quyết định, lý do, thời điểm, điều kiện giải phóng | Kiểm tra đúng thẩm quyền và quy tắc |
| Nhãn và liên kết | Lịch sử ánh xạ mã tạm, mã cũ, mã chính thức, phiên bản nhãn | Tránh hai mã hoạt động hoặc hai kiện bị gộp |

Không cần đưa toàn bộ ảnh và thông tin người nhận lên mọi màn hình quét. Phân quyền cho người làm ngoại lệ, chỉ hiển thị phần cần cho việc xác minh; xác định thời hạn lưu và truy cập theo chính sách của doanh nghiệp.

### Kiểm soát nhãn in lại

Nhãn mới phải gắn với đúng kiện được nhận diện. Nhân viên lấy đúng kiện khỏi vị trí giữ, đối chiếu hồ sơ, dán nhãn, kiểm tra đọc lại và ghi kết quả trước khi bàn giao. Khi xử lý nhiều kiện cùng lúc, phải có cách ngăn nhầm nhãn giữa các kiện, chẳng hạn hoàn tất từng kiện tại điểm dán nhãn được kiểm soát.

Nhãn cũ gây nhầm cần được che hoặc vô hiệu hóa theo quy trình, đồng thời giữ bằng chứng cần thiết. Không xóa lịch sử mã cũ. Nếu tem cũ có giá trị làm bằng chứng, cách xử lý phải vừa giữ được chứng cứ vừa tránh để băng chuyền đọc nhầm. Mã tạm cũng phải được nhận biết là đã liên kết và không còn dùng làm hồ sơ đang mở độc lập.

## 7. Quét trùng, sai thứ tự và mất kết nối

### Các tình huống dễ nhầm khi quét trùng

**Một kiện được gửi lại cùng sự kiện:** thiết bị có thể gửi lại sau khi chờ phản hồi. Với cùng mã sự kiện, hệ thống không được tạo thêm hồ sơ, thêm lần bàn giao hay in thêm nhãn. Kết quả xử lý trước được trả lại hoặc được nhận diện là đã tiếp nhận.

**Một kiện được nhân viên quét lại:** đây có thể là lần kiểm tra nhãn mới hoặc một thao tác ở vị trí khác. Cần lưu như một lần quan sát mới nếu có giá trị, nhưng không tự tạo lại ngoại lệ đã mở hoặc lặp tác động chuyển trạng thái.

**Hai kiện khác nhau cùng mã:** đây là xung đột danh tính, không phải dữ liệu trùng có thể bỏ qua. Nếu ở hai vị trí hoặc có bằng chứng hai vật thể riêng biệt, giữ xử lý phù hợp cho cả hai và mở điều tra. Dùng mỗi mã vận đơn làm khóa chống trùng sẽ che mất tình huống này, nhất là mô hình nhiều kiện trên một vận đơn.

### Sự kiện đến sai thứ tự

Ví dụ: sự kiện quét lỗi được lưu lúc 09:05 nhưng mất mạng, đến 09:20 mới truyền về. Trong thời gian đó, hồ sơ đã được xác minh và bàn giao lại lúc 09:15. Sự kiện đến muộn cần được giữ trong lịch sử và đánh giá theo thời điểm phát sinh, không tự kéo kiện đang chia chọn trở lại trạng thái mới phát hiện ngoại lệ.

Không chỉ sắp xếp theo giờ thiết bị rồi áp dụng mọi sự kiện. Đồng hồ có thể lệch và thiết bị có thể ghi sai. Cần xét quan hệ với hồ sơ ngoại lệ, trình tự xử lý đã xác nhận và bằng chứng bàn giao. Nếu dữ liệu đến muộn cho thấy một xung đột chưa được giải quyết, hệ thống tạo cảnh báo hoặc yêu cầu kiểm tra, không âm thầm bỏ qua chỉ để giữ trạng thái đẹp.

### Mất kết nối

Phương án ngoại tuyến cần trả lời rõ:

- Có được mở hồ sơ tạm ngoại tuyến không và mã đó có tránh trùng giữa thiết bị không?
- Danh sách mã lưu cục bộ có đủ tin cậy cho thao tác nào? Điều kiện nào buộc chờ tra lại nguồn chính?
- Ai giữ kiện trong lúc chưa đồng bộ và ghi bàn giao bằng cách nào?
- Khi có mạng, dữ liệu trùng hoặc liên kết xung đột được đưa vào hàng chờ xử lý nào?

Phương án an toàn mặc định cho kiện chưa rõ danh tính là nhận giữ có bằng chứng, không giải phóng chỉ dựa trên kết quả “không tìm thấy” ngoại tuyến. Một quy trình dự phòng khác chỉ được dùng khi đã được phê duyệt, xác định rõ phạm vi quyền quyết định và cách đối soát sau đó. “Đồng bộ thành công” chỉ nói dữ liệu đã được nhận; không đồng nghĩa liên kết danh tính đã hợp lệ hoặc kiện đã được phép xuất.

## 8. Phối hợp và chuyển cấp khi chưa xử lý xong

| Vai trò | Trách nhiệm chính | Không thay thế được |
|---|---|---|
| Nhân viên chia chọn | Phát hiện, tách luồng và bàn giao kiện ngoại lệ | Không tự quyết định danh tính khi thiếu căn cứ |
| Nhân viên xử lý ngoại lệ | Nhận giữ, tra cứu, tập hợp bằng chứng, cập nhật hồ sơ | Không tự sửa dữ liệu nguồn ngoài quyền |
| Điều phối/giám sát hub | Phân công, xử lý quá hạn, phê duyệt theo thẩm quyền, kiểm kê | Không phê duyệt bằng cách bỏ trống chứng cứ |
| Đơn vị gửi hàng/chủ dữ liệu | Xác minh bảng kê, cung cấp hoặc sửa hồ sơ nguồn có kiểm soát | Không thay cho xác nhận kiện vật lý tại hub |
| Hỗ trợ hệ thống | Xử lý lỗi tra cứu, truyền dữ liệu, nhật ký kỹ thuật | Không quyết định hàng thuộc khách nào chỉ từ lỗi hệ thống |
| Bộ phận đối soát | Kiểm tra hệ quả chứng từ và COD nếu liên kết có sai lệch | Không dùng chênh lệch tiền làm căn cứ duy nhất ghép kiện |

Thời hạn xử lý nên có ít nhất mốc kiểm tra ban đầu, mốc chuyển giám sát và mốc rà soát tồn quá hạn. Phải xác định thời gian tính từ lúc phát hiện hay lúc nhận vào khu ngoại lệ, có tạm dừng khi chờ bên khác không và ai phải phản hồi. Không dùng việc đổi người phụ trách hoặc đổi lý do để đặt lại tuổi tồn.

Bàn giao cuối ca phải đối chiếu **hàng thực tế với hồ sơ đang giữ**, không chỉ chuyển danh sách trên màn hình. Mỗi hồ sơ chưa xong cần có vị trí, người phụ trách mới, việc đang chờ, đầu mối đã hỏi và thời điểm kiểm tra tiếp theo. Chuyển cấp quản lý không tự chuyển trách nhiệm giữ hàng nếu chưa có xác nhận bàn giao vật lý.

Nếu hết thời hạn mà vẫn chưa rõ danh tính, hồ sơ chuyển sang quy trình điều tra hàng chưa xác định theo chính sách được phê duyệt. Việc hoàn hàng, bồi thường hoặc xử lý hàng tồn là quyết định riêng, cần bằng chứng và thẩm quyền riêng; không phải kết quả tự động của lỗi đọc mã.

## 9. Tác động đến chứng từ, giao một phần và COD

Khi kiện được giữ, bảng kê xuất chỉ được phản ánh kiện thực sự đủ điều kiện và đã bàn giao. Nếu vận đơn có hai kiện nhưng chỉ một kiện được xuất, bảng kê phải thể hiện đúng một kiện cùng liên kết vận đơn, không ghi đủ số lượng theo kế hoạch ban đầu. Chênh lệch giữa số kiện dự kiến, thực nhận và thực xuất cần có lý do truy vết.

Hồ sơ ngoại lệ không phải bằng chứng giao hàng. Đóng ngoại lệ tại hub không được tạo bằng chứng giao thành công, không tăng lần giao và không ghi nhận đã thu COD.

Số tiền COD phải lấy từ hồ sơ nguồn có thẩm quyền sau khi danh tính được xác nhận. Không sao chép số tiền từ một tem cũ chưa xác minh hoặc từ ứng viên “có vẻ đúng”. Khi đơn nhiều kiện chỉ đi tiếp một phần, quy tắc thu toàn bộ, thu theo phần hoặc chỉ thu khi đủ hàng phải được quyết định ở nghiệp vụ giao nhận và thu hộ. Hub phải truyền chính xác kiện đang giữ, không tự chia tiền theo số kiện.

Nếu việc liên kết nhầm đã lan đến giao nhận, đối soát cần nối được chuỗi: mã tạm → mã kiện từng được gắn → mã đúng sau đính chính → lần giao và bằng chứng giao hàng liên quan → dòng bảng kê COD. Chênh lệch tiền phải được xử lý bằng nghiệp vụ điều chỉnh có căn cứ, không sửa âm thầm số tiền hoặc trạng thái giao để ép bảng kê cân.

## 10. Sản phẩm mẫu — tình huống xuyên suốt

Các mã và thời điểm dưới đây là dữ liệu giả định phục vụ bài học. Mô hình tình huống cho phép một vận đơn có nhiều kiện và cho phép tách chuyến khi điều kiện dịch vụ cho phép; việc này không thay đổi quy tắc thu hộ đã cấu hình.

### Dữ kiện

- Hub `HB02` nhận chuyến `IN-48` lúc 08:00. Bảng kê dự kiến có hai kiện `K-730-1`, `K-730-2` thuộc `VD-730` của đơn `DH-730`.
- `K-730-1` có nhãn đọc được, không có lệnh giữ, đã xác nhận nhận tại hub.
- Có một kiện khác trong cùng đơn vị chứa, tem chính bị rách. Nhân viên chưa có bằng chứng để xác nhận đó chính là `K-730-2`.
- Lúc 08:06, hub tạo mã tạm `EX-HB02-0186`; lúc 08:08, nhân viên ngoại lệ nhận giữ tại ô `NG-03`.
- Lúc 08:12, mã phụ còn đọc được được tra cứu nhưng dịch vụ quá thời gian chờ.
- Lúc 08:25, tra cứu thành công cho thấy mã phụ liên kết với `K-730-2`. Hồ sơ nguồn đến và dấu hiệu nhãn còn lại phù hợp; người có thẩm quyền xác nhận liên kết lúc 08:30 theo quy tắc xác minh của tình huống.
- Lúc 08:32, nhãn mới được dán và kiểm tra đọc lại thành công. Lúc 08:34, tra cứu tuyến hiện hành cho thấy kiện phải chuyển đến cửa `C4`, không còn dùng cửa `C2` trên kế hoạch trước đó.
- Lúc 08:38, bên chia chọn xác nhận nhận kiện tại `C4`. Lúc 08:40, một sự kiện lỗi tra cứu phát sinh lúc 08:12 mới được đồng bộ lại.

### Phân tích

Tại 08:06, hồ sơ chỉ được khẳng định có một kiện chưa rõ danh tính, đang thuộc trách nhiệm hub. Bảng kê có dòng `K-730-2` là manh mối, không đủ để tự gắn kiện bị rách tem vào dòng còn thiếu. Trạng thái tiếp nhận của `K-730-2` chỉ được ghi nhận khi có căn cứ xác minh tương ứng; lịch sử phải phân biệt lúc giữ vật lý chưa rõ mã với lúc xác nhận liên kết, không giả lập một lần quét thành công lúc 08:00.

Tại 08:12, kết quả là chưa tra cứu được, không phải mã không tồn tại. Kiện tiếp tục ở `NG-03`; không tạo vận đơn thay thế.

Tại 08:30, danh tính được giải quyết nhưng kiện chưa được bàn giao trở lại. In nhãn tại 08:32 không đóng hồ sơ. Kết quả tra tuyến tại 08:34 ngăn việc đưa kiện đến cửa cũ chỉ vì đã có kế hoạch trước đó.

Tại 08:38, hồ sơ có thể đóng xử lý ngoại lệ tại hub vì đã có nhận diện hợp lệ, kiểm tra nhãn, tuyến còn hiệu lực và xác nhận bên nhận. Việc đóng này không có nghĩa kiện đã rời hub, đến hub sau hoặc được giao cho người nhận.

Tại 08:40, sự kiện cũ được bổ sung vào lịch sử tra cứu của hồ sơ, không mở lại ngoại lệ và không thay vị trí hiện tại thành `NG-03`. Nếu thiết bị gửi lại đúng mã sự kiện đã được lưu thì không tạo thêm một bản ghi nghiệp vụ gây tác động lặp.

### Sản phẩm đầu ra hoàn chỉnh: hồ sơ quyết định và đối chiếu

Bộ kết quả dưới đây ghép hồ sơ giữ hàng, điều kiện trả luồng và ảnh hưởng lên chứng từ thành một sản phẩm có thể dùng để nghiệm thu tình huống. Các mốc là sự kiện riêng biệt, không gom thành một lần “xử lý thành công”.

| Mốc | Bản ghi phải có | Kết quả nghiệp vụ sau sự kiện |
|---|---|---|
| 08:06 | `EX-HB02-0186`, nguồn `IN-48`, lý do tem rách, người phát hiện, bằng chứng ban đầu | Hồ sơ mở, danh tính chính thức chưa xác nhận; không tự gắn `K-730-2` |
| 08:08 | Xác nhận nhận giữ hồ sơ trên tại `NG-03`, bên giao và bên nhận | Nhân viên ngoại lệ chịu trách nhiệm tại `NG-03`; còn chờ xác minh |
| 08:12 | Nhật ký tra mã phụ: nguồn tra, dữ liệu đọc, kết quả `LOOKUP_UNAVAILABLE`, thời điểm phát sinh | Vẫn giữ hàng; không ghi `NOT_FOUND`, không tạo vận đơn mới |
| 08:25–08:30 | Kết quả tra nguồn chính, tham chiếu mã phụ, bảng kê nguồn và nhãn còn lại; người duyệt liên kết | Ánh xạ duy nhất `EX-HB02-0186` → `K-730-2` → `VD-730`; giữ nguyên lịch sử lúc chưa rõ danh tính |
| 08:32 | Phiên bản nhãn cấp lại, người in/dán, kết quả quét kiểm tra | Danh tính đã giải quyết, nhãn đạt; hồ sơ chưa đóng, kiện vẫn tại khu ngoại lệ |
| 08:34 | Tra tuyến/lệnh giữ hiện hành và căn cứ chọn `C4` | Đủ điều kiện chờ bàn giao tới `C4`; không dùng kế hoạch `C2` đã cũ |
| 08:38 | Xác nhận bên chia chọn nhận đúng `K-730-2` tại `C4`, liên kết hồ sơ và nhãn | Kết thúc trách nhiệm giữ ngoại lệ, đóng hồ sơ; chưa có bằng chứng xuất hub hay giao thành công |
| 08:40 | Nhật ký lỗi phát sinh 08:12, thời điểm nhận 08:40, mã sự kiện để nhận biết gửi lại | Bổ sung lịch sử nếu chưa có; không lùi trạng thái, đổi vị trí hay phát sinh bàn giao/in nhãn lần nữa |

**Đối chiếu cuối luồng:** `EX-HB02-0186` đóng với một ánh xạ danh tính có bằng chứng, một lần nhận giữ và một lần bàn giao trở lại được xác nhận. `K-730-1` không bị đổi trạng thái chỉ vì kiện thứ hai lỗi nhãn. Với dữ kiện đã cho, không ghi nhận xuất hub cho `K-730-2`, không tạo lần giao, bằng chứng giao hàng hay dòng đã thu COD; chưa có sự kiện thực tế để chứng minh các kết quả đó. Bảng kê xuất sau này chỉ ghi kiện khi có bàn giao xuất thực sự, không lấy việc đóng ngoại lệ làm thay thế.

Bốn lựa chọn thiết kế cần giữ khi chuyển bộ kết quả này thành yêu cầu hệ thống:

1. **Tách mã tạm khỏi mã chính thức và giữ lịch sử ánh xạ:** giúp truy người giữ kiện từ lúc 08:06 mà không dựng một lần quét thành công cho `K-730-2` trong quá khứ.
2. **Tách xác minh danh tính khỏi quyền đi tiếp và đóng hồ sơ:** nhãn đúng vẫn có thể gặp lệnh giữ; hồ sơ chỉ đóng sau xác nhận của bên nhận, không phải sau khi máy in báo thành công.
3. **Tách thời điểm phát sinh khỏi thời điểm nhận và dùng mã sự kiện:** ghi được sự kiện muộn mà không tái áp dụng lỗi cũ; gửi lại cùng sự kiện không làm số tồn ngoại lệ bị trừ hay tăng hai lần.
4. **Dùng phạm vi từng kiện khi tổng hợp vận đơn:** hai kiện cùng `VD-730` không đồng nghĩa cả hai đã đi cùng một chặng; nghĩa vụ COD và lần giao không được suy ra từ trạng thái ngoại lệ tại hub.

### Biến thể cần quyết định khác

Nếu mã phụ tại 08:25 trả về hai kiện ứng viên, bước xác nhận lúc 08:30 không đủ điều kiện diễn ra. Kiện tiếp tục được giữ; `K-730-2` vẫn chưa được xác nhận là vật thể đó. Không chọn ứng viên trùng bảng kê chỉ để kịp chuyến.

Nếu tại 08:34 xuất hiện lệnh giữ hợp lệ, kiện dù đã có nhãn mới vẫn không được trả luồng. Hồ sơ cần phân biệt “đã rõ danh tính” với “đang chờ xử lý lệnh giữ”, kèm trách nhiệm tiếp theo.

## 11. Quy tắc và tiêu chí nghiệm thu

Các tiêu chí dưới đây tập trung vào kết quả vận hành có thể quan sát, không chỉ kiểm tra một thông báo trên giao diện.

| Tình huống kiểm thử | Kết quả cần chứng minh |
|---|---|
| Không đọc được tem, chưa có mã chính thức | Tạo được hồ sơ tạm và vị trí giữ; không tạo đơn/vận đơn mới; không gán tuyến suy đoán |
| Nhập tay mã gần giống một bản ghi | Hệ thống không tự xác nhận danh tính nếu chưa đạt quy tắc bằng chứng; giữ dữ liệu nhập và phương thức nhập |
| Tra cứu hợp lệ trả về không có bản ghi | Ghi nhận nguồn và thời điểm tra; chuyển nhánh chờ xác minh dữ liệu, không đánh đồng với lỗi mạng |
| Dịch vụ tra cứu quá thời gian chờ | Hiển thị chưa tra cứu được; kiện vẫn được giữ; thử lại không tạo nhiều hồ sơ cho cùng kiện |
| Gửi lại cùng mã sự kiện nhận giữ | Chỉ có một tác động nhận giữ; không tăng số kiện tồn hoặc phát sinh bàn giao lặp |
| Hai kiện vật lý cùng mang một mã | Phát hiện hoặc cho phép khai báo xung đột; không tự gộp; truy vết được vị trí từng kiện |
| Xác nhận liên kết khi còn hai ứng viên | Bị chặn hoặc chuyển thẩm quyền theo quy tắc, không cho in nhãn được coi là hợp lệ để đi tiếp |
| In nhãn thành công nhưng chưa có bên nhận | Hồ sơ chưa đóng; kiện vẫn thuộc trách nhiệm giữ ngoại lệ |
| Tuyến thay đổi trong lúc chờ | Bàn giao theo tuyến hợp lệ ở bước giải phóng; lưu được căn cứ lựa chọn, không dùng mặc định tuyến cũ |
| Sự kiện lỗi cũ đến sau khi bàn giao | Giữ lịch sử, không tự lùi trạng thái hoặc tạo thêm yêu cầu in nhãn |
| Một trong hai kiện của vận đơn bị giữ | Trạng thái tổng hợp và bảng kê không báo đủ hai kiện đã đi tiếp; số lần giao không tăng |
| Đơn có COD, kiện chưa rõ danh tính | Không phát sinh dòng đã thu COD; không sao chép tiền từ bản ghi chưa xác minh |
| Hết ca, hồ sơ còn mở | Người nhận ca xác nhận số kiện thực tế, vị trí và việc đang chờ; không đặt lại tuổi tồn |
| Phát hiện liên kết sai sau khi trả luồng | Có dấu vết đính chính và xử lý tại vị trí hàng hiện tại; lịch sử liên kết cũ vẫn truy được |

Ví dụ tiêu chí theo luồng hoàn chỉnh:

> Khi nhân viên xác nhận một kiện tại ô ngoại lệ đã được liên kết hợp lệ, nhãn mới đọc được và tuyến hiện hành cho phép đi tiếp, hệ thống cho phép lập bàn giao trở lại chia chọn. Chỉ sau khi bên nhận xác nhận đúng kiện tại điểm nhận, hồ sơ mới đóng. Nếu xác nhận bị gửi lại, không có lần bàn giao thứ hai và số kiện tồn ngoại lệ không bị trừ thêm.

Trong nghiệm thu thực địa, cần lấy được cả bằng chứng hàng thực tế, nhật ký quét, hồ sơ ngoại lệ và bảng kê. Một màn hình hiện “thành công” không chứng minh hàng đã rời ô giữ hoặc danh tính đã được gắn đúng.

## 12. Theo dõi chất lượng và câu hỏi làm rõ nghiệp vụ

### Chỉ số nên theo dõi

- **Tỷ lệ phát sinh ngoại lệ:** số kiện vật lý mới rơi vào ngoại lệ chia cho số kiện thực nhận trong kỳ. Không dùng tổng số lần quét lỗi làm số kiện lỗi.
- **Tuổi tồn ngoại lệ:** thời gian từ phát hiện đến thời điểm hiện tại với hồ sơ còn mở; báo riêng thời gian chờ dữ liệu, chờ duyệt và chờ bàn giao.
- **Thời gian khôi phục luồng:** từ phát hiện đến bàn giao trở lại, không dừng đo tại lúc in nhãn.
- **Số kiện tồn không khớp hồ sơ:** so sánh hàng ở khu ngoại lệ với các hồ sơ đang thể hiện được giữ tại đó.
- **Tỷ lệ tái phát hoặc liên kết sai:** các kiện đã xử lý nhưng tiếp tục bị lỗi nhận diện, nhãn bị đọc nhầm hoặc phải đính chính danh tính.
- **Phân bố nguyên nhân:** theo nguồn đến, điểm quét, loại nhãn và thiết bị để phân biệt chất lượng tem với lỗi hệ thống.

Không đánh giá hiệu quả chỉ bằng số hồ sơ đóng trong ca. Chỉ số đó có thể khuyến khích đóng sớm trước khi bàn giao, hoặc mở lại hồ sơ mới để che thời gian tồn. Cần kết hợp thời gian xử lý, hàng thực tế và tỷ lệ phải sửa lại.

### Câu hỏi BA cần chốt với vận hành

1. Mã nào định danh kiện, mã nào định danh vận đơn; một vận đơn có bao nhiêu kiện và mã đối tác được ánh xạ thế nào?
2. Ai chịu trách nhiệm giữa lúc phát hiện tại băng chuyền và lúc khu ngoại lệ xác nhận nhận? Làm gì nếu hai bên không khớp số kiện?
3. Bằng chứng nào đủ để liên kết thủ công? Trường hợp nào cần người thứ hai duyệt, và ai xử lý khi có nhiều ứng viên?
4. Nhãn được in lại ở đâu, kiểm soát bản in thừa thế nào, mã cũ được vô hiệu hóa ra sao mà vẫn giữ được chứng cứ?
5. Khi không có mạng, những thao tác nào được phép và những thao tác nào phải chờ? Dữ liệu nào cần đối soát trước khi giải phóng?
6. Tuyến và lệnh giữ được kiểm tra lại tại bước nào? Điều kiện nào làm mất hiệu lực quyết định cho phép đi tiếp đã có?
7. Có cho phép tách chuyến khi một kiện cùng vận đơn còn giữ không? Trạng thái tổng hợp, bảng kê và thông tin cho chặng sau thể hiện phần thiếu như thế nào?
8. Thời hạn điều tra, cách chuyển ca, chuyển cấp và quy tắc xử lý tồn chưa xác định thuộc trách nhiệm của ai?

**Điểm cốt lõi:** xử lý ngoại lệ không phải là làm cho máy quét hết báo lỗi. Kết quả đạt là một kiện vật lý được nhận diện đúng, được giữ và bàn giao liên tục, đi tiếp theo điều kiện hợp lệ, đồng thời không làm sai trạng thái vận chuyển, lần giao hoặc nghĩa vụ thu hộ.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Dịch vụ quá thời gian chờ nhưng ghi “không có vận đơn” | Gộp tình trạng không biết với kết quả không tồn tại; nhân viên có thể tạo hồ sơ vận chuyển trùng | Sai: timeout → `NOT_FOUND`. Đúng: ghi `LOOKUP_UNAVAILABLE`, nguồn và giờ tra; nhận giữ rồi tra lại nguồn có thẩm quyền khi khôi phục |
| 2 | Lấy dòng còn thiếu trên bảng kê để gắn vào kiện rách tem | Bảng kê chứng minh dự kiến hàng đến, không chứng minh duy nhất vật thể; có thể gắn nhầm người nhận và COD | Giữ mã tạm; đối chiếu thêm mã phụ, nhãn còn lại và hồ sơ nguồn theo bộ bằng chứng được duyệt. Chưa đủ hoặc có hai ứng viên thì tiếp tục giữ |
| 3 | Đóng hồ sơ ngay khi in nhãn xong | Nhầm khôi phục nhãn với chuyển trách nhiệm; hàng còn ở ô ngoại lệ nhưng báo đã ra luồng | Ghi “đã rõ danh tính/chờ bàn giao”; quét kiểm tra, tra tuyến/lệnh giữ và yêu cầu bên nhận xác nhận đúng kiện trước khi đóng |
| 4 | Khử trùng theo mã vận đơn nên bỏ qua kiện thứ hai cùng mã | Nhầm định danh vận đơn, định danh kiện và định danh sự kiện; xóa dấu vết xung đột vật lý | Chống gửi lại bằng mã sự kiện trong phạm vi nguồn phát đã quy định. Hai vật thể cùng mã phải có hồ sơ/vị trí riêng để điều tra, không tự gộp |
| 5 | Sự kiện lỗi cũ đến sau kéo kiện đã bàn giao trở lại ô ngoại lệ | Cập nhật trạng thái theo thứ tự nhận, bỏ qua quan hệ nhân quả và bằng chứng giao nhận | Lưu cả hai thời điểm, gắn sự kiện vào hồ sơ cũ; chỉ bổ sung lịch sử nếu không có vấn đề mới. Mâu thuẫn mới phải tạo kiểm tra có người phụ trách, không tự sửa vị trí |
| 6 | Khi một trong hai kiện đi tiếp, báo vận đơn đã đủ hàng hoặc tự chia đôi COD | Lấy trạng thái tổng hợp thay chi tiết kiện; có thể gây giao thiếu và lệch bảng kê thu hộ | Bảng kê ghi đúng kiện thực xuất; vận đơn thể hiện phần đã đi/phần đang giữ. Giữ quy tắc COD từ nguồn được duyệt, không tạo thu tiền ở hub hay tự phân bổ theo số kiện |
| 7 | Đổi người phụ trách cuối ca rồi đặt lại thời điểm mở ngoại lệ | Đồng nhất chuyển việc với mở hồ sơ mới; che tuổi tồn và làm đứt trách nhiệm giữ hàng | Giữ nguyên thời điểm phát hiện; lưu lần giao ca gồm đối chiếu kiện thực, vị trí, bên nhận và việc đang chờ. Chỉ kết thúc trách nhiệm cũ khi nhận bàn giao được xác nhận |

## Bài thực hành

Mọi mã và thời điểm trong các bài sau là giả định độc lập; không cộng dồn hàng hoặc sự kiện giữa các bài. Các chính sách được nêu riêng chỉ áp dụng cho bài tương ứng.

### Bài 1. Phân loại lỗi và quyết định nhận giữ

Tại hub `HB04`, nhân viên có bốn kiện vật lý riêng biệt ở bàn kiểm tra. Các mã `EX-401` đến `EX-404` đã được gắn tạm; chưa kiện nào được liên kết danh tính hay được khu ngoại lệ xác nhận nhận.

| Hồ sơ | Quan sát lúc 10:00 |
|---|---|
| `EX-401` | Hai đầu đọc đều không trả chuỗi mã; nhãn rách |
| `EX-402` | Mã đúng định dạng; nguồn chính trả lời `NOT_FOUND` |
| `EX-403` | Đọc được mã; yêu cầu tra cứu quá thời gian chờ |
| `EX-404` | Đọc được mã; trả về hai bản ghi kiện khác nhau |

**Yêu cầu đầu ra:** lập bảng bốn dòng, mỗi dòng có loại lỗi, điều biết chắc, bước xử lý kế tiếp và một hành động phải chặn. Nêu ai còn giữ trách nhiệm vật lý trước khi khu ngoại lệ xác nhận nhận và tối thiểu bốn dữ liệu cần có để hoàn tất bàn giao nhận giữ.

### Bài 2. Nhật ký muộn và gửi lại cùng sự kiện

`EX-512` tại `HB05` đã liên kết hợp lệ với `K-512`. Không có mâu thuẫn danh tính mới. Thiết bị và hệ thống có các sự kiện sau; mọi thời điểm thuộc cùng ngày:

| Mã sự kiện | Phát sinh | Hệ thống nhận | Nội dung |
|---|---|---|---|
| `EV-21` | 09:02 | 09:22 | Tra cứu quá thời gian chờ, lưu ngoại tuyến |
| `EV-22` | 09:04 | 09:04 | Xác nhận nhận giữ tại `NG-05` |
| `EV-23` | 09:12 | 09:12 | Duyệt danh tính duy nhất, nhãn đã kiểm tra đạt |
| `EV-24` | 09:18 | 09:18 | Bên chia chọn nhận kiện tại `C3`; tuyến hợp lệ, không có lệnh giữ; hồ sơ đóng |
| `EV-24` | 09:18 | 09:23 | Cùng thiết bị gửi lại đúng sự kiện đã xác nhận |

**Yêu cầu đầu ra:** xác định vị trí, bên chịu trách nhiệm và trạng thái ngoại lệ lúc 09:23. Viết cách xử lý riêng cho bản đến muộn và bản gửi lại, số tác động bàn giao hợp lệ, cùng hai tiêu chí nghiệm thu chống lùi trạng thái và chống trừ tồn lần hai. Không coi mọi lần nhận dữ liệu là một sự kiện nghiệp vụ mới.

### Bài 3. Bảng kê một phần và nghĩa vụ COD

Đơn `DH-840` có hai kiện `K-840-1`, `K-840-2` thuộc `VD-840`. Nguồn có thẩm quyền quy định COD `420.000 đồng`, chỉ thu ở giao cuối khi đủ hai kiện trong cùng lần giao. Dịch vụ cho phép tách chuyến trung chuyển. Lúc 11:10:

- `K-840-1` đã xác nhận bàn giao xuất trên chuyến `OUT-17`, có dòng quét và bên nhận hợp lệ.
- Một kiện rách tem trong khu ngoại lệ được gắn `EX-840`, vị trí `NG-09`; có hai ứng viên danh tính là `K-840-2` và `K-899-1`, chưa được phê duyệt liên kết.
- Bảng kê đến có dự kiến `K-840-2`, nhưng không có bằng chứng bổ sung để xác định `EX-840` là kiện này. Chưa có lần giao cuối, bằng chứng giao hàng hay thu tiền.

**Yêu cầu đầu ra:** lập phần bảng kê xuất cho `VD-840` gồm kiện thực xuất và phần chưa xác nhận xuất; lập một dòng đối chiếu hàng giữ cho `EX-840`. Viết trạng thái tổng hợp bằng lời không khẳng định sai danh tính, số lần giao mới, số tiền đã thu phát sinh từ các sự kiện trên và nghĩa vụ COD phải giữ nguyên. Nêu một tiêu chí nghiệm thu khi nhân viên đề nghị gán `EX-840` vào dòng kiện còn thiếu để kịp chuyến.

### Bài 4. Thiết kế xử lý ngoại tuyến, cấp lại nhãn và giao ca

Tại `HB07`, nhân viên phát hiện một kiện tem mờ lúc 13:03 trong bao `B-62`. Phương án ngoại tuyến đã được duyệt chỉ cho tạo mã tạm, chụp bằng chứng cần thiết và nhận giữ có ký nhận, **không cho liên kết danh tính hoặc giải phóng hàng**. Hồ sơ `EX-HB07-022` được nhận giữ tại `NG-02` lúc 13:05. Sau đó:

- 13:12 có mạng; nguồn chính trả duy nhất `K-982`. Mã phụ, dấu nhãn còn lại và hồ sơ nguồn khớp bộ bằng chứng được duyệt.
- 13:15 giám sát có thẩm quyền xác nhận liên kết.
- 13:17 cấp lại nhãn, quét kiểm tra đạt. Thiết bị gửi lại cùng mã yêu cầu in; chưa có bằng chứng về một bản in vật lý thứ hai.
- 13:18 tra nguồn hiện hành thấy lệnh giữ còn hiệu lực. Không có quyết định gỡ giữ đến 13:25, là lúc giao ca. Nhân viên ngoại lệ ca sau nhận đúng một kiện tại `NG-02` và ký nhận lúc 13:25.

**Yêu cầu đầu ra:** thiết kế ít nhất năm tiêu chí Given–When–Then cho nhận giữ ngoại tuyến, xác minh sau nối mạng, cấp nhãn/gửi lại, chặn trả luồng do lệnh giữ và giao ca. Ghi kết quả cuối trên ba trục: xử lý ngoại lệ, vị trí/trách nhiệm vật lý, trạng thái vận chuyển. Liệt kê nội dung biên bản giao ca và chỉ rõ việc nào cần chờ chủ sở hữu lệnh giữ, không tự đặt thời điểm gỡ giữ.

## Câu hỏi tự kiểm tra

1. `NOT_FOUND` và `LOOKUP_UNAVAILABLE` khác nhau ở mức bằng chứng nào, và vì sao không được dùng chung một nhánh “không có đơn”?
2. Vì sao chỉ tìm thấy một bản ghi vẫn chưa đủ để xác nhận đúng kiện nếu mã ban đầu được nhập bằng cách đoán?
3. Mã tạm ngoại lệ khác vận đơn ở quyền nghiệp vụ nào? Việc cấp mã tạm có làm tăng số lần giao không?
4. Vì sao việc kiểm tra nhãn thành công không thay thế kiểm tra tuyến hiện hành và xác nhận bàn giao?
5. Khi chuyển ca hoặc chuyển cấp quản lý, điều gì phải giữ nguyên để đo tuổi tồn và điều gì phải được xác nhận để chuyển trách nhiệm giữ hàng?
6. Nếu phát hiện liên kết nhầm sau khi hàng đã tới chặng giao cuối và bảng kê COD có chênh lệch, cần nối những bằng chứng nào thay vì sửa tiền để ép cân?
7. Tại sao mã vận đơn không phải khóa đủ an toàn để bỏ sự kiện trùng, đặc biệt khi có hai vật thể cùng mã?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1. Phân loại lỗi và quyết định nhận giữ

| Hồ sơ | Phân loại và điều biết chắc | Bước tiếp theo | Hành động phải chặn |
|---|---|---|---|
| `EX-401` | Không đọc được mã; biết có một kiện tem rách, chưa có mã ứng viên | Nhận giữ và xác minh qua nguồn đến, bằng chứng được phép; đã thử hai đầu đọc thì không quét lặp vô hạn | Không đoán ký tự rồi lấy bản ghi gần giống |
| `EX-402` | Không tìm thấy bản ghi tại nguồn đã tra, thời điểm đã tra; chưa kết luận kiện không hợp lệ | Lưu kết quả/nguồn/giờ tra, nhận giữ và yêu cầu chủ dữ liệu xác minh hồ sơ nguồn | Không tự tạo vận đơn mới |
| `EX-403` | Chưa tra cứu được; có mã đọc được nhưng chưa biết có bản ghi hay không | Ghi `LOOKUP_UNAVAILABLE`, giữ hàng, thử lại khi có nguồn tra đáng tin cậy | Không đổi timeout thành `NOT_FOUND` hoặc giải phóng vì không thấy dữ liệu |
| `EX-404` | Xung đột danh tính; chưa có một liên kết duy nhất | Giữ kiện, tập hợp bằng chứng và chuyển người có thẩm quyền xử lý xung đột | Không chọn bản ghi mới nhất hoặc bản khớp địa chỉ nhất |

Trước khi bên ngoại lệ xác nhận nhận, người đang giữ tại bàn kiểm tra vẫn chịu trách nhiệm theo quy trình, không phải chỉ cần bấm “chuyển xử lý”. Bàn giao cần mã hồ sơ gắn đúng vật thể, vị trí nhận, bên giao, bên nhận và thời điểm/xác nhận nhận; thêm nguồn đến và bằng chứng hiện có giúp nối việc điều tra. Các thông tin này chứng minh chuyển giữ thực tế dù chưa có mã kiện chính thức.

### Bài 2. Nhật ký muộn và gửi lại cùng sự kiện

Lúc 09:23, hồ sơ vẫn **đã đóng xử lý ngoại lệ**; vị trí ghi nhận cuối là điểm chia chọn `C3`, bên chia chọn đã xác nhận nhận chịu trách nhiệm. Không có dữ kiện cho phép suy ra kiện đã xuất hub. `EV-21` được thêm vào lịch sử với lúc phát sinh 09:02, lúc nhận 09:22 và kết quả chưa tra cứu được; không mở lại hồ sơ vì đây là lỗi cũ trước khi đã xác minh hợp lệ. Lần nhận `EV-24` thứ hai trả kết quả đã xử lý, không tạo tác động bàn giao mới.

Có **một** tác động bàn giao trở lại và một lần giảm tồn giữ ngoại lệ. Hai tiêu chí nghiệm thu:

- Given hồ sơ đã đóng bằng `EV-24`, When nhận `EV-21` muộn không chứa xung đột mới, Then lịch sử có lỗi tra cứu 09:02 nhưng trạng thái không lùi, vị trí không đổi thành `NG-05`.
- Given `EV-24` đã được xử lý, When nhận lại cùng mã sự kiện từ cùng nguồn, Then số bàn giao và số kiện tồn giữ không thay đổi thêm, không cấp yêu cầu in nhãn mới.

Cách xử lý này giữ đầy đủ dấu vết mà không nhầm thứ tự nhận dữ liệu với thứ tự vận hành đã được xác nhận.

### Bài 3. Bảng kê một phần và nghĩa vụ COD

| Phần đối chiếu | Ghi nhận đúng lúc 11:10 |
|---|---|
| Kiện đã xuất của `VD-840` | `K-840-1`, chuyến `OUT-17`, dẫn chiếu quét và bên nhận hợp lệ; thực xuất một kiện |
| Phần chưa xác nhận xuất | `K-840-2` chưa có xác nhận xuất, cần xác minh vị trí/danh tính; không ghi chắc đang ở `NG-09` |
| Hàng giữ độc lập | `EX-840`, một kiện tại `NG-09`, danh tính chưa xác nhận, hai ứng viên `K-840-2`/`K-899-1`, người giữ theo hồ sơ ngoại lệ |

Trạng thái tổng hợp: “Đã xuất một trong hai kiện; kiện còn lại chưa xác nhận xuất. Có hồ sơ hàng chưa rõ danh tính đang điều tra, chưa xác nhận thuộc vận đơn này.” Không cộng `EX-840` như một kiện chính thức thứ ba và cũng không tự trừ nó khỏi dòng còn thiếu.

Không phát sinh lần giao mới và số tiền đã thu từ các sự kiện này là **0 đồng**. Nghĩa vụ nguồn vẫn là `420.000 đồng`, chỉ thu ở giao cuối khi đủ hai kiện trong cùng lần giao; không chia `210.000 đồng` theo số kiện hoặc ghi đã thu khi quét xuất. Chứng cứ xuất hub không phải bằng chứng giao hàng hay nộp tiền.

Given `EX-840` còn hai ứng viên và chưa được duyệt, When người dùng chọn `K-840-2` chỉ vì còn thiếu trên bảng kê, Then chặn xác nhận liên kết/trả luồng, giữ hồ sơ tại `NG-09` và yêu cầu bằng chứng theo quy tắc. Điều này tránh chuyển áp lực kịp chuyến thành quyết định sai danh tính và COD.

### Bài 4. Thiết kế xử lý ngoại tuyến, cấp lại nhãn và giao ca

Một bộ tiêu chí phù hợp gồm:

1. **Nhận giữ ngoại tuyến:** Given mất mạng và có kiện thực tại `HB07`, When tạo `EX-HB07-022` và nhận tại `NG-02` lúc 13:05 theo phương án duyệt, Then lưu hồ sơ/bằng chứng/ký nhận chờ đồng bộ, không gán danh tính hay quyền đi tiếp.
2. **Xác minh sau nối mạng:** Given đã đồng bộ hồ sơ không bị trùng, nguồn chính trả duy nhất `K-982` và đủ bộ bằng chứng, When giám sát phê duyệt lúc 13:15, Then lưu ánh xạ cùng người duyệt và lịch sử lúc chưa rõ mã; không giả lập một lần quét nhận mã chính thức lúc 13:03.
3. **Cấp nhãn và gửi lại:** Given yêu cầu cấp nhãn đã được xử lý, When nhận lại cùng mã yêu cầu in, Then trả kết quả đã xử lý, không tự cấp quyền in thêm hay tăng phiên bản. Nếu sau đó phát hiện bản in vật lý thừa thì kiểm soát/vô hiệu hóa theo quy trình; dữ kiện hiện tại chưa chứng minh có hai tem.
4. **Chặn trả luồng:** Given nhãn đã kiểm tra đạt nhưng lệnh giữ còn hiệu lực lúc 13:18, When đề nghị trả về chia chọn, Then từ chối bàn giao trả luồng, giữ kiện tại `NG-02` và ghi đầu mối xử lý lệnh giữ.
5. **Giao ca:** Given hồ sơ còn mở và có một kiện thực tại `NG-02`, When ca sau kiểm đếm, đối chiếu và ký nhận lúc 13:25, Then đổi người chịu trách nhiệm giữ, giữ nguyên thời điểm phát hiện 13:03, lý do đang chờ và lịch sử liên kết/nhãn; không đóng ngoại lệ.

Kết quả cuối: trục ngoại lệ **đã rõ danh tính, còn chờ quyết định lệnh giữ**; trục vật lý **một kiện tại `NG-02`, ca sau đã nhận trách nhiệm**; trục vận chuyển **không ghi xuất hub hoặc trả luồng chia chọn**, không tăng lần giao hay ghi thu COD. Không cần suy diễn một trạng thái vận chuyển khác khi đề chưa cho lịch sử vận chuyển trước đó.

Biên bản giao ca ghi `EX-HB07-022` ↔ `K-982`, số kiện một, vị trí `NG-02`, bên giao/nhận, giờ ký, thời điểm phát hiện, bộ bằng chứng, người duyệt, phiên bản nhãn/kết quả quét, mã yêu cầu in và việc gửi lại, lệnh giữ hiện hành, đầu mối được phân công và lần kiểm tra tiếp theo theo SLA vận hành. Việc gỡ giữ phải chờ chủ sở hữu có thẩm quyền; nếu được gỡ, vẫn phải tra lại tuyến/điều kiện hiện hành rồi xác nhận bàn giao trước khi đóng. Như vậy, giao ca chuyển trách nhiệm chứ không thay quyết định giữ hàng.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–7</summary>

1. **Mức bằng chứng tra cứu:** `NOT_FOUND` là nguồn đã được chỉ định thực sự trả lời không có bản ghi tại thời điểm tra; `LOOKUP_UNAVAILABLE` là chưa có câu trả lời đáng tin cậy. Gộp hai loại có thể dẫn đến tạo vận đơn trùng hoặc xử lý hàng dựa trên kết luận không tồn tại chưa được chứng minh.
2. **Một kết quả không chữa được đầu vào đoán:** mã nhập sai có thể khớp duy nhất một kiện khác. Vẫn phải chứng minh liên kết giữa vật thể và bản ghi bằng bộ bằng chứng được phê duyệt, không chỉ dựa vào số lượng kết quả tra.
3. **Quyền của mã tạm:** mã tạm chỉ theo dõi ngoại lệ, bằng chứng và trách nhiệm giữ; không cấp quyền định tuyến, xác lập nghĩa vụ thu hộ hay thay vận đơn. Việc cấp mã tại hub không phải hoạt động giao cuối nên không tăng số lần giao.
4. **Ba kiểm tra khác mục đích:** quét nhãn chứng minh khả năng đọc của nhãn đang gắn; tra tuyến/lệnh giữ chứng minh quyền đi tiếp hiện tại; bên nhận xác nhận chứng minh chuyển trách nhiệm thực tế. Bỏ một trong các bước có thể cho hàng vào cửa cũ, vượt lệnh giữ hoặc đóng khi hàng vẫn nằm tại ô ngoại lệ.
5. **Tuổi tồn và trách nhiệm:** giữ nguyên thời điểm phát hiện và lịch sử chờ, không đặt lại khi đổi người/lý do. Chỉ chuyển trách nhiệm vật lý khi đối chiếu đúng kiện, vị trí, bên giao/bên nhận và có xác nhận nhận; thông báo chuyển cấp không thay cho bàn giao.
6. **Chuỗi bằng chứng phải nối được:** hồ sơ mã tạm, các ánh xạ cũ và đính chính, nhật ký quét/bàn giao, kiện ở chặng hiện tại, lần giao và bằng chứng giao hàng liên quan, nghĩa vụ COD nguồn, dòng đã thu và bảng kê/đối soát tương ứng. Dùng nghiệp vụ điều chỉnh có lý do và thẩm quyền; không ghi đè lịch sử hay sửa tiền để che sai lệch vì cần xác định đúng hàng, tiền và bên chịu trách nhiệm.
7. **Ba định danh không thay thế nhau:** một vận đơn có thể chứa nhiều kiện và mỗi kiện có nhiều sự kiện hợp lệ; hai vật thể cùng mã lại có thể là xung đột cần điều tra. Chỉ chống gửi lại bằng định danh sự kiện trong phạm vi nguồn đã quy định, còn giữ dấu vết từng vật thể/hồ sơ; bỏ mọi dữ liệu trùng mã vận đơn sẽ làm mất cả quan sát hợp lệ lẫn dấu hiệu dán trùng tem.

</details>

## Checklist nghiệm thu

- [ ] Thử riêng không đọc được mã, mã sai định dạng, `NOT_FOUND`, `LOOKUP_UNAVAILABLE` và nhiều ứng viên; mỗi loại dẫn tới đúng nhánh, không tự tạo vận đơn.
- [ ] Tạo được hồ sơ và nhận giữ một kiện chưa có mã chính thức với vị trí, người giao/nhận và bằng chứng nguồn đến; không mất trách nhiệm giữa điểm phát hiện và khu ngoại lệ.
- [ ] Kiểm tra hai vật thể mang cùng mã vẫn truy được bằng hai hồ sơ/vị trí riêng, không bị chống trùng theo vận đơn làm mất một kiện.
- [ ] Chỉ xác nhận liên kết khi đủ bộ bằng chứng và đúng thẩm quyền; lịch sử mã tạm, mã chính thức và đính chính tra lại được.
- [ ] Cấp lại nhãn có phiên bản, người in/dán, kiểm tra đọc lại và kiểm soát nhãn cũ/bản thừa; gửi lại cùng yêu cầu không tự cấp thêm lần in.
- [ ] Kiện đã rõ danh tính nhưng còn lệnh giữ hoặc thiếu đích hợp lệ không được trả luồng; tra lại tuyến hiện hành trước khi giải phóng.
- [ ] In nhãn thành công nhưng chưa có bên nhận thì hồ sơ còn mở; xác nhận bàn giao lặp không đóng/trừ tồn thêm lần nữa.
- [ ] Nhận sự kiện lỗi cũ sau khi bàn giao vẫn giữ lịch sử và hai thời điểm, không tự lùi trạng thái hay vị trí; mâu thuẫn mới được chuyển kiểm tra.
- [ ] Thử mất mạng và khôi phục: chỉ cho thao tác ngoại tuyến đã duyệt, đối soát trùng/xung đột trước khi cấp quyền đi tiếp.
- [ ] Đối chiếu bảng kê xuất với từng kiện thực bàn giao; vận đơn nhiều kiện phản ánh đúng phần chưa đi, không phát sinh lần giao, bằng chứng giao hàng hay thu COD từ việc đóng ngoại lệ.
- [ ] Khi có liên kết sai ảnh hưởng COD, nối được nhật ký kiện, đính chính, bằng chứng giao hàng và dòng bảng kê thu hộ; không sửa âm thầm nghĩa vụ hoặc số đã thu để cân tiền.
- [ ] Giao ca đối chiếu số kiện thực, vị trí, người nhận, việc đang chờ; tuổi tồn tính từ phát hiện và không bị đặt lại khi chuyển cấp.

## Tài liệu tham khảo

- [GS1 — GS1 General Specifications](https://www.gs1.org/standards): Tra cứu các khóa định danh, vật mang dữ liệu và yêu cầu chất lượng/khả năng đọc mã để phân biệt lỗi nhãn với lỗi xác định bản ghi. Tìm tài liệu theo đúng tên trong danh mục tiêu chuẩn chính thức.
- [GS1 — GS1 Logistic Label Guideline](https://www.gs1.org/standards): Tra cứu cấu trúc nhãn logistics, vai trò SSCC và cách gắn định danh với đơn vị logistics khi rà soát cấp lại nhãn. Đơn vị logistics theo GS1 không mặc nhiên trùng đơn hàng hoặc vận đơn nội bộ; cần ánh xạ rõ trong mô hình đang dùng.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu cấu trúc sự kiện truy vết, thời điểm sự kiện/thời điểm ghi nhận, địa điểm và cơ chế khai báo đính chính để thiết kế nhật ký không mất lịch sử khi sự kiện đến muộn hoặc liên kết bị xác nhận sai.

Các tài liệu trên cung cấp chuẩn định danh, nhãn và dữ liệu truy vết; không ấn định bộ bằng chứng, thời hạn xử lý, quyền gỡ giữ hay quy tắc COD riêng của doanh nghiệp. Những quy tắc vận hành đó phải được chủ sở hữu nghiệp vụ xác nhận trước khi nghiệm thu.
