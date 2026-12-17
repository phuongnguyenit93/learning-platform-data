# Bàn giao hàng hỏng để giám định, trả lại hoặc xử lý theo quyết định

> **Trọng tâm bài học:** Thiết kế bàn giao hàng hỏng theo đúng kiện, phạm vi thực giao nhận và quyết định được ủy quyền, từ nơi giữ ban đầu đến giám định, hoàn hoặc điểm nhận kết quả. **Nguyên tắc cốt lõi:** Mỗi lần đổi bên giữ phải có bằng chứng gắn với phần hàng thực tế; nhận hàng không đồng nghĩa nhận lỗi, và hoàn hàng không tự hoàn tiền hay đóng sự cố.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và lượt bàn giao để không đóng nhầm phạm vi hàng.
- Xác định điều kiện xuất, vai trò phê duyệt và bằng chứng chuyển bên giữ cho từng nhánh giám định, hoàn hoặc xử lý được phép.
- Thiết kế quy tắc chuyển trạng thái khi giao nhận một phần, từ chối nhận hoặc thay đổi quyết định giữa hành trình.
- Kiểm chứng nhật ký quét mã để xử lý quét trùng, đồng bộ sai thứ tự và ghi nhận ngoại tuyến mà không tăng số lượng giả.
- Tính khoản lệch COD từ bằng chứng thu và nộp, đồng thời tách việc đóng chặng vật lý khỏi đóng đầu việc tài chính.

## Bối cảnh áp dụng

Một kiện bị hỏng không kết thúc hành trình nghiệp vụ khi nhân viên đưa nó vào khu chờ xử lý. Kiện có thể phải chuyển sang nơi giám định, trả về chủ hàng, đóng gói lại hoặc chuyển cho đơn vị xử lý đã được chấp thuận. Qua mỗi chặng, doanh nghiệp cần trả lời được: hàng nào đã đi, ai đang giữ, tình trạng lúc giao và nhận ra sao, quyết định nào cho phép di chuyển, và bằng chứng nào xác nhận kết quả.

Bài học tập trung vào thiết kế luồng bàn giao trong logistics đối với hàng hóa thông thường, không nguy hại, không sinh học. Mọi thao tác đều thuộc quy trình được ủy quyền. Không áp dụng quy trình này để tự xử lý hàng có dấu hiệu nguy hiểm hoặc hàng thuộc diện kiểm soát đặc biệt; trường hợp vượt phạm vi phải dừng luồng thông thường và chuyển đến người có thẩm quyền.

Sau bài học, người học có thể xác định đối tượng cần theo dõi, điều kiện cho phép bàn giao, bằng chứng cần lưu và tiêu chí nghiệm thu cho cả trường hợp bình thường lẫn giao thiếu, quét trùng, lệch thứ tự, mất kết nối hoặc lệch COD.

## 1. Phân biệt việc giữ hàng, kết luận hư hỏng và quyết định xử lý

Ba việc này thường xảy ra gần nhau nhưng không có cùng ý nghĩa:

- **Giữ và bảo quản hàng:** xác định đơn vị, người và vị trí đang giữ hàng. Việc đưa hàng vào khu cách ly nội bộ giúp tránh xuất nhầm nhưng chưa xác định ai phải bồi thường.
- **Giám định hoặc đánh giá tình trạng:** thu thập và kết luận theo phạm vi được giao, chẳng hạn kiểm tra ngoại quan, xác nhận số lượng hoặc đánh giá khả năng tiếp tục giao. Báo cáo giám định là đầu vào cho quyết định xử lý, trừ khi quy trình đã trao rõ thẩm quyền quyết định cho bên đánh giá.
- **Quyết định xử lý:** cho phép thực hiện một hành động cụ thể đối với một phạm vi hàng cụ thể. Ví dụ: chuyển đi giám định, hoàn về người gửi hoặc đóng gói lại rồi chờ chỉ thị giao tiếp.

Biên bản nhận hàng hỏng không tự chứng minh lỗi thuộc bên giao. Báo cáo xác nhận hư hỏng cũng không tự cho phép tiêu hủy. BA cần thể hiện riêng người có quyền ra quyết định, người thực hiện và người xác nhận kết quả; không gộp tất cả thành một nút “đã xử lý”.

Các mốc thời gian như hạn giám định, thời gian lưu giữ hoặc thời hạn khiếu nại phải lấy từ chính sách, hợp đồng và yêu cầu áp dụng đã được doanh nghiệp xác nhận. Các ví dụ trong bài không đặt ra thời hạn hay nghĩa vụ pháp lý chung.

## 2. Theo dõi đúng đối tượng, không đóng nhầm toàn bộ đơn hàng

| Đối tượng | Ý nghĩa trong luồng hàng hỏng | Sai sót cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại gồm nhiều dòng hàng, có thể được giao một phần | Một kiện hỏng làm cả đơn bị đánh dấu đã hoàn hoặc đã mất |
| Kiện hàng | Đơn vị vật lý được quét, chứa hàng và được bàn giao | Chỉ lưu mã đơn khiến không biết kiện nào đang nằm tại kho |
| Vận đơn | Hồ sơ vận chuyển theo mô hình của doanh nghiệp | Dùng vận đơn gốc như thể hành trình giao thuận và hành trình hoàn luôn là một |
| Lần giao | Một lần thực hiện giao nhận với kết quả, thời điểm và bằng chứng riêng | Ghi đè lần giao không thành công bằng lần giao sau, làm mất dấu phát hiện hỏng |
| Hồ sơ sự cố | Tập hợp tình trạng, phạm vi hàng ảnh hưởng, bằng chứng và hướng xử lý | Mỗi lần chuyển kho tạo một sự cố không liên kết với sự cố ban đầu |
| Lệnh và lượt bàn giao | Lệnh xác định kế hoạch; mỗi lượt ghi nhận phần thực tế đã giao nhận | Xem một lần quét là bằng chứng đã nhận toàn bộ lệnh |

Quan hệ giữa đơn hàng, kiện và vận đơn phải được xác nhận theo mô hình thực tế. Không mặc định một đơn chỉ có một kiện hoặc một vận đơn chỉ có một lần giao. Khi tạo vận đơn hoàn, cần liên kết lại vận đơn gốc và các kiện bị ảnh hưởng, không đổi mã gốc để xóa dấu hành trình trước.

Nếu mở kiện để giám định hoặc tách phần hỏng khỏi phần còn dùng được, phải có quyền mở, ghi nhận số lượng trước và sau, đơn vị tính, người chứng kiến nếu quy trình yêu cầu và quan hệ mã cũ với mã mới. Mã mới không làm biến mất lịch sử của kiện cũ. Không cộng “một kiện” với “hai sản phẩm” để đối chiếu số lượng; phải đối chiếu theo đúng cấp hàng và đơn vị đã khai báo.

## 3. Chốt trách nhiệm qua từng lần bàn giao

Một luồng điển hình có thể gồm điểm phát hiện hỏng, khu giữ hàng tại kho, đơn vị vận chuyển nội bộ, nơi giám định và nơi nhận cuối cùng. Mỗi lần đổi người giữ cần có một bản ghi bàn giao, kể cả khi tất cả các bên đều thuộc cùng doanh nghiệp.

| Vai trò | Trách nhiệm cần thể hiện trong quy trình |
|---|---|
| Nhân viên phát hiện | Xác định mã hàng, ghi nhận tình trạng quan sát được, giữ nguyên bằng chứng và báo sự cố |
| Người giữ hàng hiện tại | Kiểm đếm, bảo quản, xác nhận phần đã xuất và phần còn giữ |
| Người phê duyệt | Chấp thuận tuyến xử lý, phạm vi, nơi nhận và điều kiện thực hiện theo thẩm quyền |
| Người vận chuyển | Nhận đúng số lượng và tình trạng được ghi nhận, chịu trách nhiệm bảo quản trong chặng được giao |
| Bên giám định | Nhận hàng theo phạm vi được phép, lập báo cáo và bàn giao lại hoặc chuyển tiếp theo chỉ thị hợp lệ |
| Bên nhận cuối | Xác nhận thực nhận, tình trạng và các ngoại lệ tại điểm đích |
| Điều phối sự cố | Theo dõi các phần chưa khép kín, xử lý sai lệch và tổng hợp hồ sơ |
| Đối soát COD, bồi thường | Xử lý tiền trên chứng từ riêng có liên kết với sự cố và hành trình |

**Trách nhiệm giữ hàng** trả lời ai đang giữ vật lý tại một thời điểm. **Trách nhiệm gây thiệt hại** cần căn cứ khác và có thể chưa được kết luận. Hệ thống không nên buộc người nhận hàng hỏng phải chọn “nhận lỗi” mới có thể ký nhận thực tế.

Khi một bên từ chối nhận, phải biết hàng vẫn nằm ở đâu và ai giữ. Trạng thái “từ chối” chỉ mô tả kết quả dự kiến bàn giao, không giải quyết việc quản lý vật lý của kiện.

## 4. Điều kiện trước khi xuất hàng khỏi nơi đang giữ

Một lệnh bàn giao nên được kiểm tra theo sáu nhóm điều kiện:

1. **Nhận diện:** đọc được mã kiện, mã sự cố và phạm vi ảnh hưởng. Mã không đọc được phải qua quy trình nhận diện thay thế có kiểm soát, không tự tạo một kiện không liên kết.
2. **Quyết định:** có chỉ thị còn hiệu lực cho đúng mục đích. Quyết định “chuyển giám định” không phải là quyền “hoàn cho chủ hàng”.
3. **Phạm vi:** số lượng, đơn vị tính và các mã hàng nằm trong phạm vi được duyệt; trừ phần đã thực hiện hoặc đang được giữ chỗ trong lệnh khác.
4. **Nơi nhận:** bên nhận, địa chỉ hoặc vị trí kho, người hoặc vai trò có quyền nhận và điều kiện nhận đã rõ.
5. **Bảo quản và bằng chứng:** bao bì, tem niêm phong nếu áp dụng, ảnh và tình trạng được ghi nhận đủ để so sánh tại điểm nhận. Không che dấu hư hỏng cũ bằng việc đóng gói lại.
6. **Liên kết vận hành:** có tuyến hoặc chuyến phù hợp, mã vận đơn mới nếu cần, phiếu xuất và chứng từ đi kèm; không bị khóa bởi yêu cầu lưu bằng chứng hoặc chỉ thị khác còn hiệu lực.

Ví dụ, một quyết định cho phép chuyển kiện K-03 đến điểm giám định G-01 không hợp lệ cho việc chuyển K-03 về kho người gửi. Người dùng phải xin thay đổi quyết định đúng thẩm quyền, không sửa trực tiếp địa chỉ nhận trên phiếu đã xuất.

Các giá trị chưa xác nhận như số lượng bên trong kiện niêm phong cần được ghi là chưa kiểm tra. Không biến thông tin khai báo thành thông tin đã kiểm đếm.

## 5. Luồng bàn giao và điểm xác nhận vật lý

```mermaid
flowchart TD
    A[Phát hiện và ghi nhận hàng hỏng] --> B[Giữ hàng tại vị trí xác định]
    B --> C[Kiểm tra quyết định và điều kiện xuất]
    C -->|Chưa đủ| D[Chờ bổ sung hoặc điều chỉnh]
    D --> C
    C -->|Đủ điều kiện| E[Lập lệnh và chuẩn bị bàn giao]
    E --> F[Xác nhận xuất thực tế]
    F --> G[Theo dõi bên giữ và chặng vận chuyển]
    G --> H[Kiểm đếm, đối chiếu tại điểm nhận]
    H -->|Khớp| I[Xác nhận phần đã nhận]
    H -->|Lệch hoặc từ chối| J[Ghi ngoại lệ và xác định nơi giữ thực tế]
    J --> K[Điều phối giải quyết phần chênh lệch]
    I --> L[Giám định hoặc xử lý đúng quyết định]
    K -->|Phần đã giải quyết hợp lệ| L
    L --> M[Thu bằng chứng kết quả và đối chiếu hồ sơ]
```

Sơ đồ thể hiện hướng đi chính. Nếu ngoại lệ chưa được giải quyết, chỉ phần đã xác nhận hợp lệ mới được đi tiếp; phần còn tranh chấp vẫn phải được theo dõi riêng. Không dùng mũi tên đi tiếp như quyền bỏ qua sai lệch.

### Trước khi xe hoặc người vận chuyển nhận hàng

Người xuất và người nhận đối chiếu danh sách kiện, số lượng, tình trạng và niêm phong. Phiếu cần phân biệt phần dự kiến với phần thực giao. Nếu lệnh có năm kiện nhưng mới giao bốn kiện, chỉ bốn kiện được ghi đã xuất trong lượt đó. Kiện còn lại giữ vị trí và người giữ cũ.

### Trong chặng vận chuyển

Lưu người hoặc đơn vị đang giữ hàng, phương tiện/chuyến nếu nghiệp vụ cần, điểm đi và điểm đến. Khi đổi người vận chuyển giữa chặng, bổ sung một lượt bàn giao thay vì chỉ thay tên người phụ trách trong bản ghi cũ.

### Tại điểm nhận

Bên nhận xác nhận mã hàng, số lượng, tình trạng và ngoại lệ. Bên giao ký xuất không đủ để khẳng định bên đích đã nhận. Bằng chứng nhận có thể là xác nhận điện tử hoặc chứng từ được số hóa theo quy trình đã duyệt, nhưng phải gắn với đúng lượt và phạm vi thực nhận.

Nếu bên nhận thấy hư hỏng tăng thêm, ghi nhận tình trạng mới và liên kết với bằng chứng trước đó. Không xóa mô tả hư hỏng ban đầu hoặc tự kết luận bên vận chuyển đã gây hư hỏng chỉ từ sự khác biệt ảnh.

## 6. Ba nhánh xử lý có điểm kết thúc khác nhau

### 6.1. Chuyển để giám định

Lệnh cần nêu rõ mục đích đánh giá, đối tượng, quyền được mở hoặc lấy mẫu nếu có, hồ sơ gửi kèm và cách nhận lại hàng. Trong phạm vi bài học, không hướng dẫn thử nghiệm kỹ thuật hay thao tác xử lý vật chất.

Các mốc cần phân biệt:

- Đơn vị giám định đã nhận hàng.
- Đã hoàn tất hoạt động đánh giá và có báo cáo gắn đúng mã hàng.
- Đã có quyết định tiếp theo sau báo cáo.
- Hàng đã được nhận lại hoặc chuyển tiếp theo quyết định đó.

“Có báo cáo” không đồng nghĩa “hàng đã trả về”. Nếu bên giám định vẫn giữ hàng chờ chỉ thị, hồ sơ phải thể hiện điều đó. Khi báo cáo chỉ đánh giá ngoại quan, không dùng nó làm bằng chứng xác nhận toàn bộ chất lượng bên trong.

### 6.2. Trả lại người gửi hoặc chủ hàng theo quyết định

Xác nhận đúng bên có quyền nhận và địa chỉ nhận hoàn được duyệt. Lập liên kết giữa vận đơn hoàn, vận đơn gốc, kiện và sự cố. Không tự hoàn toàn bộ đơn nếu chỉ một phần được chấp thuận.

Hoàn thành chặng hoàn cần có bằng chứng giao hoàn cho đúng bên, ghi rõ số lượng và tình trạng. Nếu bên nhận hoàn từ chối hoặc chỉ nhận một phần, ghi kết quả thực tế và mở xử lý phần còn lại. Không đánh dấu “đã hoàn thành” vì xe đã đến địa chỉ.

Việc hoàn vật lý không tự hoàn tiền cho người mua, hủy khoản phải thu hoặc xác nhận mức bồi thường. Các việc đó cần chứng từ và quyền xử lý tài chính tương ứng.

### 6.3. Thực hiện phương án khác đã được phê duyệt

Phương án có thể là đóng gói lại, lưu giữ tiếp, giao lại hoặc chuyển cho bên xử lý hàng thông thường được ủy quyền. Quyết định phải chỉ rõ hành động, phạm vi, bên thực hiện, điều kiện và bằng chứng đầu ra cần có.

Đóng gói lại phải giữ được liên kết mã hàng và tình trạng trước/sau. Cho phép đóng gói lại không tự cho phép sửa hàng, bán lại hoặc tiếp tục giao. Việc làm thay đổi không thể khôi phục, như loại bỏ hoặc tiêu hủy hàng thông thường, phải được chặn nếu thiếu phê duyệt đúng thẩm quyền hoặc chưa hết yêu cầu bảo toàn bằng chứng; bài học chỉ mô tả kiểm soát hồ sơ, không hướng dẫn thao tác thực hiện.

Biên bản kết quả phải ghi phần thực tế đã làm. Nếu được duyệt xử lý mười đơn vị nhưng thực hiện chín, không đóng lệnh mười đơn vị. Đơn vị còn lại vẫn cần vị trí, người giữ và hướng tiếp theo.

## 7. Mô hình trạng thái nên tách thành các trục

Một trường trạng thái duy nhất dễ dẫn đến những giá trị mơ hồ như “hàng hỏng đã xử lý”. Có thể tách tối thiểu các trục sau, rồi ánh xạ sang mô hình hệ thống hiện có:

| Trục | Giá trị minh họa | Điều cần trả lời |
|---|---|---|
| Tình trạng hàng | Ghi nhận hỏng; chờ đánh giá; đã có kết luận | Tình trạng nào đã được quan sát hoặc kết luận? |
| Vị trí và bên giữ | Khu giữ hàng A; đơn vị vận chuyển; điểm giám định | Hiện ai giữ hàng ở đâu? |
| Quyết định | Chờ duyệt; có hiệu lực; bị thay thế; bị thu hồi | Được phép làm gì và theo phiên bản nào? |
| Thực hiện bàn giao | Dự thảo; sẵn sàng; đã xuất; nhận một phần; đã nhận đủ; có ngoại lệ | Bao nhiêu hàng đã đi và được nhận? |
| Hồ sơ sự cố | Đang xử lý; chờ chứng từ; đủ điều kiện đóng; đã đóng | Những việc nào còn thiếu để kết thúc hồ sơ? |
| Đối soát tiền | Chưa đến hạn; chờ đối soát; khớp; lệch | Khoản COD hoặc bồi thường đã được xác nhận đến đâu? |

Đây là mô hình minh họa, không yêu cầu doanh nghiệp dùng đúng các nhãn trên. Quy tắc quan trọng là không cho một cập nhật ở trục này âm thầm xác nhận các trục khác.

Ví dụ, “đã nhận đủ tại điểm giám định” chỉ kết thúc một lượt vận chuyển. Nó không chuyển đơn hàng sang “giao thành công”, không đóng sự cố và không xóa số COD dự kiến của phần hàng chưa giao.

### Một số quy tắc chuyển trạng thái cần ghi rõ

| Từ trạng thái | Sự kiện và điều kiện | Kết quả được phép |
|---|---|---|
| Dự thảo | Phạm vi và quyết định hợp lệ; bên nhận đã xác định | Sẵn sàng bàn giao |
| Sẵn sàng | Xác nhận xuất cho từng phần thực giao, có người nhận chặng | Đã xuất phần tương ứng; phần chưa xuất còn ở nơi giữ cũ |
| Đã xuất | Xác nhận nhận hợp lệ cho một phần nhỏ hơn phần đã xuất | Nhận một phần; phần còn lại chưa được xác nhận tại đích |
| Đã xuất hoặc nhận một phần | Tổng nhận khớp phạm vi đã xuất; ngoại lệ đã ghi nhận | Đã nhận đủ cho phạm vi của lượt, chưa tự đóng sự cố |
| Đã xuất | Có yêu cầu hủy lệnh | Không xóa lịch sử; mở xử lý dừng/chuyển hướng hoặc nhận lại theo thẩm quyền |
| Đã nhận | Có kết quả giám định | Lưu kết quả; vẫn giữ bên đang giữ hàng cho đến lượt bàn giao tiếp theo |

Không cho nhận vượt số lượng đã xuất hợp lệ chỉ bằng cách sửa con số trên màn hình. Phải xác minh đó là lỗi nhập, hàng đi ngoài danh sách hay mã bị nhầm, rồi dùng quy trình điều chỉnh có dấu vết.

## 8. Hồ sơ và bằng chứng tối thiểu

Một thiết kế hồ sơ có thể dùng cấu trúc sau:

| Nhóm | Trường cần quan tâm | Giá trị nghiệp vụ |
|---|---|---|
| Liên kết | Mã sự cố, đơn hàng, kiện, vận đơn gốc/hoàn, lần giao, lệnh/lượt bàn giao | Truy ngược được hành trình và ảnh hưởng đúng phạm vi |
| Phạm vi | Mã hàng, số lượng, đơn vị tính, dự kiến, thực xuất, thực nhận, chênh lệch | Không dùng tổng lệnh để thay số thực tế |
| Tình trạng | Mô tả ngoại quan, mức kiểm tra, ảnh, tình trạng bao bì/niêm phong | So sánh tại các điểm bàn giao, phân biệt khai báo và kiểm tra |
| Quyền thực hiện | Mã và phiên bản quyết định, người duyệt, hiệu lực, mục đích, giới hạn | Chứng minh hành động nằm trong quyền được giao |
| Bên giữ | Bên giao/nhận, vai trò, vị trí trước/sau, người vận chuyển | Xác định nơi cần truy tìm hoặc kiểm đếm khi lệch |
| Thời gian | Thời điểm xảy ra, thời điểm ghi nhận trên thiết bị, thời điểm hệ thống nhận | Nhận diện cập nhật muộn và sai thứ tự |
| Bằng chứng | Xác nhận của các bên, ảnh, phiếu, báo cáo, lý do từ chối | Chứng minh từng mốc thực tế thay vì chỉ lưu trạng thái |
| Kiểm soát thay đổi | Người tạo/sửa, lý do, bản ghi đính chính, liên kết bản bị thay thế | Không mất lịch sử khi sửa lỗi |

Ảnh chụp không có mã liên kết hoặc chữ ký không rõ ký cho phần nào đều làm yếu khả năng đối chiếu. Nếu ký cho cả danh sách, danh sách phải là phiên bản cố định được gắn với xác nhận. Thêm một kiện vào danh sách sau khi ký phải có xác nhận mới cho phần thay đổi.

Bằng chứng giao hàng cho người mua và bằng chứng bàn giao hàng hỏng là hai loại hồ sơ khác nhau. Ảnh người vận chuyển giao kiện cho điểm giám định không phải bằng chứng người mua đã nhận hàng.

Hồ sơ chỉ mở cho các vai trò cần xử lý. Việc gửi hàng cho bên giám định không mặc nhiên cho phép chia sẻ toàn bộ thông tin khách hàng, lịch sử tiền hoặc hồ sơ khác không liên quan. Chỉ cung cấp dữ liệu cần thiết cho nhiệm vụ đã được duyệt.

## 9. Kiểm soát quét mã, cập nhật muộn và mất kết nối

### Quét trùng

Thiết bị gửi lại cùng một sự kiện vì chưa nhận được phản hồi không được tạo thêm một lần xuất hoặc nhận. Hệ thống cần nhận biết mã sự kiện đã xử lý và trả lại kết quả cũ, đồng thời có thể lưu lần thử lại để truy vết.

Hai sự kiện có mã khác nhau nhưng cùng mô tả việc nhận cùng kiện trong cùng lượt cũng cần kiểm tra trùng nghiệp vụ. Ngược lại, cùng một kiện được quét tại kho xuất rồi tại kho nhận là hai mốc hợp lệ. Quy tắc chống trùng phải xét loại sự kiện, mã kiện và lượt bàn giao, không khóa vĩnh viễn mọi lần quét sau của kiện.

### Cập nhật sai thứ tự

Thiết bị ở điểm nhận có thể đồng bộ trước thiết bị tại kho xuất. Khi đó hệ thống lưu sự kiện nhận và bằng chứng dưới trạng thái chờ đối chiếu, không xóa sự kiện và không tự bịa một lần xuất.

Sau khi sự kiện xuất đến, kiểm tra đúng lệnh, đúng kiện, đúng bên, phạm vi và trình tự vật lý. Chỉ khi khớp mới xác nhận chuỗi trạng thái. Nếu thời điểm, vị trí hoặc số lượng không phù hợp, chuyển ngoại lệ cho điều phối thay vì dùng thời điểm hệ thống nhận làm thứ tự duy nhất.

### Mất kết nối

Phải chốt trước thao tác nào được phép ngoại tuyến. Một chính sách minh họa là cho phép thu bằng chứng và ghi nhận việc giữ hàng tại khu cách ly theo quyền đã cấp, nhưng không cho xuất hoàn hoặc thực hiện phương án không thể khôi phục khi chưa xác minh được quyết định còn hiệu lực.

Bản ghi ngoại tuyến cần có mã sự kiện, thiết bị, người thực hiện, thời điểm xảy ra, phạm vi hàng và bằng chứng. Khi kết nối lại, kiểm tra quyền và quyết định có còn phù hợp tại thời điểm hành động, xử lý trùng và xung đột. Nếu đã phát sinh chuyển giữ vật lý theo phạm vi được phép, phải lưu bên giữ thực tế cùng trạng thái chờ xác minh, không hiển thị như hàng chưa từng rời vị trí cũ.

Nếu không thể xác minh điều kiện cần thiết để xuất, giữ hàng tại vị trí được phép và chuyển điều phối. Màn hình cần phân biệt “đã lưu trên thiết bị”, “đã đồng bộ” và “đã được hệ thống chấp nhận”; một dấu tích tải ảnh không đủ để báo bàn giao hoàn tất.

### Quyết định thay đổi trong lúc đang vận chuyển

Khi quyết định bị thay thế, không áp phiên bản mới bằng cách ghi đè lệnh đã thực hiện. Cần biết phần nào đã xuất theo phiên bản cũ, phần nào chưa xuất và hành động tiếp theo cho mỗi phần. Bên đang giữ phải nhận được chỉ thị hợp lệ cho việc dừng, nhận lại hoặc chuyển hướng. Việc hệ thống lưu quyết định mới chưa chứng minh người vận chuyển đã nhận và thực hiện chỉ thị.

## 10. Hàng hỏng, giao một phần và COD

COD cần được theo dõi từ chính sách thu và bằng chứng thu thực tế, không suy trực tiếp từ trạng thái hỏng hoặc hoàn.

Cần phân biệt ít nhất:

- Số tiền dự kiến phải thu cho phạm vi giao được phép.
- Số tiền thực tế đã thu theo lần giao và chứng từ.
- Số tiền người thu đã nộp hoặc chuyển giao.
- Khoản hoàn tiền đã được duyệt và thực hiện, nếu có.
- Khoản chênh lệch đang đối soát.

Một kiện hỏng bị giữ lại trước khi giao không có nghĩa đã thu tiền rồi hoàn. Nếu hệ thống tính COD theo cả vận đơn, việc giao một phần phải có quy tắc thương mại được duyệt về số tiền được thu; không tự chia đều tiền theo số kiện. Tương tự, bồi thường hàng hỏng không tự bù vào tiền COD người giao đang phải nộp.

Khi xác nhận bàn giao hàng hỏng, có thể liên kết bảng kê COD của lần giao gốc để điều phối hiểu ảnh hưởng, nhưng không cho nhân viên kho tự sửa tiền đã thu chỉ bằng việc chọn “hoàn hàng”. Sửa khoản thu cần luồng đính chính tài chính riêng, có lý do và bằng chứng.

## 11. Sản phẩm mẫu: một kiện hỏng trong đơn ba kiện

### Dữ kiện minh họa

Đây là tình huống tự chứa để học, không phải chính sách mặc định:

- Đơn DH-410 có ba kiện K-01, K-02, K-03 trên vận đơn VD-410.
- Chính sách thương mại của tình huống cho phép giao một phần. Bảng phân bổ đã được duyệt xác định COD của mỗi kiện là 400.000 đồng; tổng ban đầu là 1.200.000 đồng.
- Lần giao LG-01 giao thành công K-01 và K-02, có bằng chứng nhận và thu tổng cộng 800.000 đồng. K-03 có bao bì hỏng, chưa giao cho người mua và chưa thu 400.000 đồng tương ứng.
- K-03 được giữ tại khu H của kho A, gắn hồ sơ SC-410. Số lượng bên trong chưa được kiểm tra.
- Quyết định QD-11 phiên bản 1 chỉ cho chuyển nguyên kiện K-03 đến điểm giám định G, không cho tự mở tại kho A hoặc tự hoàn.

### Theo dõi các mốc

| Mốc | Bản ghi đúng | Điều không được suy diễn |
|---|---|---|
| Phát hiện tại LG-01 | K-03 hỏng ngoại quan; chưa giao; chưa thu phần COD của kiện | Toàn đơn không được coi là thất bại vì hai kiện đã giao |
| Kho A giữ hàng | K-03 tại khu H, có người giữ và bằng chứng tình trạng | Chưa có kết luận nguyên nhân hoặc trách nhiệm bồi thường |
| Xuất sang G | Lượt BG-01 xuất 1 kiện theo QD-11 v1, người vận chuyển xác nhận nhận | Không ghi đã đến G chỉ vì đã xuất kho |
| G xác nhận nhận | BG-01 nhận 1 kiện, có ghi nhận tình trạng và người nhận | Không dùng chứng từ này làm bằng chứng giao cho người mua |
| G có báo cáo | Báo cáo BC-11 gắn K-03, kết luận trong phạm vi được giao | Chưa được tự hoàn hoặc xử lý khác |
| Có quyết định tiếp | QD-12 cho hoàn K-03 về người gửi, lập vận đơn hoàn VH-410 | Không đổi K-01, K-02 sang hoàn |
| Người gửi nhận hoàn | Bằng chứng nhận K-03 và tình trạng, kết thúc chặng hoàn | Không tạo khoản hoàn 400.000 đồng vì khoản này chưa từng được thu |

Nếu thiết bị của G gửi hai lần cùng xác nhận nhận BG-01, tổng nhận vẫn là một kiện. Nếu bản ghi nhận đến máy chủ trước bản ghi xuất, hồ sơ chờ đối chiếu cho đến khi chuỗi bằng chứng khớp.

Giả sử bảng kê tiền của LG-01 thể hiện đã thu 800.000 đồng nhưng chỉ có 780.000 đồng được xác nhận nộp, không có khoản khấu trừ được duyệt. Chênh lệch cần làm rõ là:

```text
800.000 đồng đã thu - 780.000 đồng đã nộp = 20.000 đồng chưa đối soát được
```

Không lấy 400.000 đồng chưa thu của K-03 để xóa hoặc giảm chênh lệch 20.000 đồng. Chặng hoàn K-03 có thể hoàn tất về vật lý trong khi đầu việc đối soát tiền vẫn mở. Theo giả định quản trị của tình huống này, hồ sơ tổng hợp SC-410 chỉ đóng khi đầu việc đối soát đã được giải quyết hoặc được chuyển giao rõ người chịu trách nhiệm theo điều kiện đóng hồ sơ đã duyệt; không đóng rồi bỏ quên khoản lệch.


### Bộ quy tắc nghiệm thu hoàn chỉnh của SC-410

Bảng dưới đây cùng bảng mốc phía trên là sản phẩm phân tích để vận hành và kiểm thử dùng chung. Số lượng tại điểm giám định và tại người gửi là hai lượt khác nhau, không cộng thành hai kiện của đơn.

| Mã | Given – Điều kiện đầu vào | When – Sự kiện | Then – Kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | K-03 ở kho A; QD-11 v1 còn hiệu lực, chỉ cho chuyển đến G | Người dùng chọn xuất hoàn về người gửi | Chặn hành động sai mục đích; K-03 vẫn do kho A giữ, chưa có mốc xuất hoàn |
| AC-02 | QD-11 v1 hợp lệ cho BG-01; hai bên xác nhận thực giao nguyên kiện | Xuất K-03 đến G | Ghi thực xuất 1 kiện, tình trạng chưa kiểm tra bên trong và người vận chuyển đang giữ; chưa ghi G đã nhận |
| AC-03 | BG-01 đã xuất hợp lệ; G xác nhận đúng K-03 và bằng chứng nhận | Sự kiện nhận được chấp nhận | Ghi thực nhận 1 kiện, G là bên giữ; LG-01 vẫn chỉ giao thành công K-01, K-02 cho người mua |
| AC-04 | Xác nhận nhận BG-01 của G đã được xử lý | Cùng mã sự kiện được gửi lại | Trả kết quả trước, tổng nhận BG-01 vẫn 1 kiện; không tạo thêm bàn giao |
| AC-05 | Nhận BG-01 đến trước bản ghi xuất | Chưa đủ chuỗi đối chiếu, rồi bản ghi xuất đến và khớp | Ban đầu lưu bằng chứng chờ đối chiếu; sau đó xác nhận một chuỗi hợp lệ, không sinh xuất giả và không cộng lại số nhận |
| AC-06 | Có BC-11, sau đó QD-12 hợp lệ cho hoàn K-03 | Lập lượt BG-02 trên VH-410 và người gửi xác nhận nhận đúng kiện | BG-02 có mốc xuất từ bên giữ tại G, mốc nhận của người gửi và bằng chứng tình trạng; kết thúc chặng hoàn K-03, giữ liên kết BG-01 và SC-410 |
| AC-07 | LG-01 có bằng chứng thu 800.000 đồng, nộp 780.000 đồng, không có khấu trừ được duyệt | Đối soát sau khi K-03 đã hoàn | Ghi lệch 20.000 đồng cùng người xử lý; 400.000 đồng của K-03 vẫn là khoản chưa thu, không tạo hoàn tiền và không bù khoản lệch |

Tại đầu ra cuối của kịch bản, K-01 và K-02 đã giao cho người mua; K-03 đã được người gửi nhận hoàn theo BG-02. BG-01 và BG-02 kết thúc phạm vi vận chuyển riêng khi đủ bằng chứng; báo cáo BC-11 và các phiên bản quyết định vẫn được giữ. SC-410 còn đầu việc tiền 20.000 đồng cho đến khi xử lý xong hoặc chuyển giao trách nhiệm đúng điều kiện đóng đã được duyệt. Nếu người gửi từ chối nhận, AC-06 chưa đạt: giữ BG-02 ở trạng thái ngoại lệ, ghi bên đang giữ thực tế và xin chỉ thị tiếp, không giả lập chữ ký nhận.

### Ba lựa chọn thiết kế và lý do

1. **Theo dõi đến cấp kiện và lượt:** BG-01 là A → G, BG-02 là G → người gửi; mỗi lượt có phạm vi và chứng từ riêng. Cách này giữ được trách nhiệm bảo quản từng chặng mà không làm K-01, K-02 bị hoàn theo K-03.
2. **Khóa hành động theo mục đích và phiên bản quyết định:** BC-11 cung cấp kết luận nhưng không cấp quyền hoàn; phải có QD-12 trước BG-02. Quyền mở kiện cũng phải được cấp riêng nếu cần, không suy ra từ quyền chuyển kiện đi giám định.
3. **Tách sự kiện gốc, trạng thái đã xác minh và đối soát tiền:** lưu nhận đến sớm để không mất bằng chứng nhưng chỉ chấp nhận sau đối chiếu; xử lý lặp không cộng số lượng. Bên giữ có thể đã đổi trong khi tiền chưa khớp, vì vậy không dùng một nút “đã xử lý” cho cả hàng và COD.

## 12. Ngoại lệ phải có đường xử lý, không chỉ có thông báo lỗi

| Ngoại lệ | Cách xử lý nghiệp vụ cần thiết |
|---|---|
| Kiện ngoài danh sách được đưa tới điểm nhận | Ghi hàng thực tế đang giữ, chặn gán bừa vào lệnh; điều phối xác minh nguồn và lập chứng từ hợp lệ |
| Thiếu kiện tại điểm nhận | Xác nhận phần đã nhận, ghi phần chưa xác nhận và bên giữ cuối cùng đã biết; mở truy tìm, chưa tự kết luận mất |
| Bên nhận từ chối vì tình trạng khác mô tả | Lưu lý do, bằng chứng hai bên và nơi giữ thực tế; xin chỉ thị tiếp, không để kiện mất người chịu trách nhiệm |
| Niêm phong không khớp | Ghi ngoại lệ và bảo toàn bằng chứng; kiểm tra theo thẩm quyền, không tự sửa số niêm phong cũ cho khớp |
| Ảnh thiếu hoặc không tải được | Lưu phần đã ghi và trạng thái bằng chứng còn thiếu; áp điều kiện chặn hoặc người duyệt ngoại lệ theo chính sách |
| Một phần hàng được chấp thuận hoàn, phần khác chờ giám định | Tách phạm vi và lệnh, giữ liên kết sự cố; không chuyển cả kiện chứa nhiều phần nếu chưa có phương án tách được phép |
| Bên giám định chuyển hàng sang bên khác | Chỉ thực hiện khi có quyền và nơi nhận được duyệt; phải bổ sung lượt bàn giao, không chỉ đổi tên điểm giữ |
| Người dùng nhập nhầm kết quả đã nhận | Đính chính có lý do và người duyệt theo quyền; không xóa bằng chứng hay chỉnh lùi âm thầm |
| Quyết định đã hết hiệu lực trước lúc xuất | Chặn xuất, giữ hàng ở vị trí xác định và yêu cầu phê duyệt lại; không dùng bản quyết định đã tải về làm quyền mặc định |

Đối với hàng chưa tìm thấy sau bàn giao, cần nối sang quy trình thất lạc với liên kết hồ sơ gốc. “Chưa thấy” và “đã xác nhận mất” là hai mốc khác nhau. Bài này không thay thế quy trình điều tra nguyên nhân, xác định trách nhiệm hoặc bồi thường.

## 13. Tiêu chí nghiệm thu theo kết quả vận hành

Các tiêu chí sau minh họa cách kiểm tra luồng đã phân tích. Mỗi tiêu chí cần được điều chỉnh theo mô hình quyền và chính sách doanh nghiệp.

| Tình huống kiểm thử | Kết quả cần quan sát |
|---|---|
| Quyết định chỉ cho giám định nhưng người dùng chọn hoàn | Hệ thống chặn xuất hoàn, nêu điều kiện còn thiếu; không thay đổi vị trí/bên giữ |
| Lệnh có ba kiện, lượt đầu thực xuất hai kiện | Hai kiện có mốc xuất và bên giữ mới; kiện còn lại vẫn ở vị trí cũ, số chưa xuất là một |
| Bên đích chỉ nhận một trong hai kiện đã xuất | Chỉ một kiện được nhận; kiện còn lại nằm trong ngoại lệ chặng, không hiển thị nhận đủ |
| Gửi lại đúng mã sự kiện nhận | Không tăng tổng nhận, không tạo thêm biên bản; trả lại kết quả đã xử lý |
| Tạo mã sự kiện mới nhưng quét nhận lại cùng kiện, cùng lượt | Phát hiện trùng nghiệp vụ; không tăng số nhận và cho tra cứu mốc trước |
| Sự kiện nhận đến trước sự kiện xuất | Lưu bằng chứng và chờ đối chiếu; sau khi khớp mới xác nhận chuỗi, không sinh mốc xuất giả |
| Mất mạng khi thao tác không được phép ngoại tuyến | Không báo đã hoàn tất; giữ hàng theo quy trình chờ, hiển thị rõ điều kiện cần kết nối |
| Có chuyển giữ ngoại tuyến được phép, sau đó đồng bộ | Lưu được bên giữ thực tế, thời điểm xảy ra và thời điểm đồng bộ; không tạo hai lượt khi gửi lại |
| Quyết định bị thay thế sau khi một kiện đã xuất | Giữ phiên bản cũ của phần đã thực hiện, chặn phần chưa xuất theo quyền cũ và yêu cầu chỉ thị cho hàng đang đi |
| Tạo vận đơn hoàn cho K-03 trong ví dụ | Liên kết lại VD-410, SC-410, K-03; không hoàn K-01 và K-02, không xóa LG-01 |
| Xác nhận nhận hoàn K-03 | Chặng hoàn có thể đóng khi đủ bằng chứng; không phát sinh hoàn tiền 400.000 đồng chưa thu |
| Đối soát LG-01: thu 800.000, nộp 780.000 đồng | Ghi chênh lệch 20.000 đồng và người xử lý; không bù bằng COD chưa thu hoặc bồi thường chưa được duyệt |
| Đổi danh sách sau khi hai bên đã ký | Không âm thầm mở rộng phạm vi chữ ký cũ; yêu cầu xác nhận phù hợp với thay đổi |

Ngoài kết quả trên màn hình, cần đối chiếu nhật ký quét mã, chứng từ bàn giao, bằng chứng giao hàng và bảng kê COD. Cùng một kịch bản phải cho số lượng và trạng thái nhất quán giữa kho, điều phối, người giao nhận và đối soát.

## 14. Các điểm cần chốt với vận hành trước khi triển khai

BA cần đi hết một ca thực tế từ lúc phát hiện hỏng đến khi hàng ra khỏi nơi giữ cuối cùng, rồi chốt các câu hỏi sau:

- Ai có quyền duyệt giám định, hoàn và các phương án khác? Những hành động nào cần phân tách người duyệt với người thực hiện?
- Quyết định áp dụng theo kiện, dòng hàng hay số lượng sản phẩm? Có cho phép tách kiện không và cần chứng từ nào?
- Điểm nào chuyển trách nhiệm giữ hàng? Bằng chứng nào đủ xác nhận bên nhận, nhất là khi ký nhận tập trung theo bảng kê?
- Giao thiếu, từ chối nhận hoặc không liên lạc được bên nhận thì hàng nằm ở đâu, ai bảo quản và ai điều phối tiếp?
- Thao tác ngoại tuyến nào được phép, thao tác nào phải dừng? Quyết định thay đổi được truyền đến người đang giữ hàng bằng cách nào và xác nhận đã nhận chỉ thị ra sao?
- COD giao một phần tính theo quy tắc nào? Ai được sửa tiền, ai nhận xử lý lệch và khi nào được đóng đầu việc tài chính?
- Đóng một lượt bàn giao, đóng một chặng hoàn và đóng toàn bộ sự cố có điều kiện gì khác nhau?

Một thiết kế đạt yêu cầu phải truy được chuỗi **hàng cụ thể → quyết định hợp lệ → xuất thực tế → bên giữ qua từng chặng → nhận thực tế → bằng chứng kết quả**. Khi chuỗi này còn đứt, việc đưa tất cả hồ sơ về trạng thái “đã xử lý” chỉ che đi công việc chưa hoàn thành.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chọn “đã hoàn” cho toàn đơn ngay khi xuất một kiện hỏng | Gộp đơn với kiện và xuất với nhận; làm mất dấu phần đã giao hoặc chưa xuất | Sai: xuất K-03 làm DH-410 đã hoàn. Đúng: chỉ ghi mốc xuất của K-03; trạng thái tổng hợp theo từng phạm vi, giữ LG-01 của K-01, K-02 |
| Xem chữ ký nhận hàng hỏng là cam kết bồi thường | Gộp trách nhiệm giữ hàng với trách nhiệm gây thiệt hại; người nhận ngại ký, chuỗi giữ hàng bị đứt | Mẫu xác nhận tách “thực nhận, tình trạng, ngoại lệ” khỏi kết luận trách nhiệm; hồ sơ bồi thường theo luồng có thẩm quyền riêng |
| Dùng báo cáo giám định để tự tạo lệnh hoàn | Nhầm chứng cứ đánh giá với quyết định cho phép hành động; hàng đi sai địa chỉ hoặc phạm vi | Kiểm tra mã, phiên bản, mục đích và hiệu lực quyết định ngay trước xuất; BC-11 phải chờ QD-12 mới được hoàn |
| Cộng thêm một kiện mỗi lần thiết bị gửi lại bản nhận | Không nhận diện sự kiện lặp và trùng nghiệp vụ; tạo số nhận vượt số xuất | Cùng mã sự kiện trả kết quả cũ; khác mã nhưng cùng kiện, cùng lượt, cùng loại mốc phải kiểm tra trùng trước khi chấp nhận |
| Xóa bản nhận đến sớm hoặc tự sinh xuất cho đủ chuỗi | Dùng thứ tự máy chủ nhận thay cho thứ tự vật lý; làm mất bằng chứng hoặc tạo lịch sử không thật | Lưu thời điểm xảy ra, thời điểm thiết bị ghi và thời điểm hệ thống nhận; treo chờ đối chiếu rồi kiểm tra chứng từ xuất thực tế |
| Báo “đã bàn giao” khi mới lưu ảnh ngoại tuyến | Gộp lưu thiết bị với hệ thống đã chấp nhận, bỏ qua quyết định bị thu hồi | Hiển thị ba mức lưu thiết bị / đồng bộ / chấp nhận; chặn xuất khi không xác minh được quyền, vẫn lưu bên giữ thực tế nếu có chuyển giữ ngoại tuyến được phép |
| Bù thiếu tiền nộp bằng COD của kiện chưa giao | Lẫn khoản chưa thu với khoản đã thu chưa nộp, hoặc dùng hoàn hàng để sửa sổ tiền | Đối chiếu riêng dự kiến, đã thu, đã nộp và hoàn tiền thực tế; trong SC-410 giữ lệch 20.000 đồng, không trừ bằng 400.000 đồng chưa thu |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ kiện giả định riêng; không cộng số lượng hay tiền giữa các bài. Mỗi kiện trong đề là một đơn vị bàn giao nguyên kiện, trừ khi đề nói khác.

### Bài 1. Kiểm tra quyền trước khi xuất

**Đầu vào:** Kho M đang giữ hai kiện T và U của sự cố SC-21. QD-21 v1 còn hiệu lực chỉ cho chuyển nguyên kiện T đến điểm giám định N, không cho mở kiện và không nhắc đến U. Các điều kiện người nhận, tuyến và chứng từ cho T đã đủ. Nhân viên đề nghị: (a) chuyển T đến N; (b) mở T tại M; (c) hoàn U về người gửi. Chưa hành động nào được thực hiện.

**Đầu ra yêu cầu:** Lập bảng ba hành động, cho phép hay chặn và căn cứ; ghi bên giữ T, U hiện tại cùng điều kiện phải bổ sung cho hai hành động bị chặn.

### Bài 2. Giao thiếu và từ chối nhận

**Đầu vào:** BG-35 được duyệt chuyển bốn kiện D, E, F, G từ kho S đến điểm R. Kho S thực xuất D, E, F; G chưa xuất. R nhận D và E, từ chối F vì tình trạng khác mô tả. Biên bản xác nhận F vẫn trên xe do người vận chuyển giữ. R quét nhận E lần nữa bằng mã sự kiện khác nhưng vẫn cùng BG-35 và cùng loại mốc nhận; chưa có bàn giao vật lý mới.

**Đầu ra yêu cầu:** Tính dự kiến, thực xuất, thực nhận, chưa xuất, đã xuất nhưng chưa được nhận tại R. Lập bảng bên giữ từng kiện, cách xử lý quét E và điều kiện để kết thúc phần ngoại lệ F.

### Bài 3. Nhận đến trước xuất và đề nghị đóng sai phạm vi

**Đầu vào:** Lệnh BG-72 dự kiến chuyển ba kiện A, B, C từ khu giữ hàng kho X đến điểm giám định Y. QD-72 chỉ cho giám định cả ba kiện, chưa cho hoàn; chưa được phép mở kiện.

- Kho X thực giao A và B cho người vận chuyển, C vẫn ở kho X.
- Y xác nhận nhận A; chưa tìm thấy B tại điểm nhận, chưa có kết luận B bị mất.
- Xác nhận nhận A được gửi lại hai lần với cùng mã sự kiện.
- Thiết bị kho X mất kết nối, nên sự kiện nhận A đến hệ thống trước sự kiện xuất A, B. Việc bàn giao đã nằm trong phạm vi được phép; sau khi đồng bộ, dữ liệu thời gian và bằng chứng của A khớp.
- Người dùng muốn sửa lệnh thành “đã nhận ba kiện” để đóng công việc, đồng thời chọn hoàn C về người gửi.

**Đầu ra yêu cầu:** (a) Tính năm lượng dự kiến, thực xuất, thực nhận, chưa xuất, chưa xác nhận tại đích; (b) xác định bên giữ hoặc bên giữ cuối cùng đã biết của A, B, C; (c) quyết định có chấp nhận hai yêu cầu trên không và hướng xử lý tiếp; (d) mô tả cách xử lý bản nhận đến sớm và các lần gửi lại.

### Bài 4. Tổng hợp quyền ngoại tuyến, hoàn hàng và COD

**Đầu vào:** Đơn DH-90 có P-1 và P-2, được phép giao một phần với phân bổ COD đã duyệt: P-1 là 300.000 đồng, P-2 là 500.000 đồng. P-1 đã giao cho người mua, có bằng chứng thu 300.000 đồng; bảng kê xác nhận nộp 290.000 đồng, không có khấu trừ được duyệt. P-2 hỏng, chưa giao, chưa thu tiền và vẫn do kho V giữ. QD-90 v1 chỉ cho chuyển P-2 đi giám định, đã bị thu hồi trước lúc xuất; chưa có quyết định thay thế. Thiết bị kho V đang ngoại tuyến và chỉ được phép ghi nhận tình trạng, bằng chứng, việc giữ hàng, không được xuất. Nhân viên muốn dùng bản v1 đã tải để xuất, rồi đóng cả hồ sơ vì dự định hoàn P-2.

**Đầu ra yêu cầu:** Lập bảng bốn số tiền: COD dự kiến ban đầu, đã thu, đã nộp, lệch thu–nộp; nêu riêng khoản chưa thu. Viết ít nhất bốn tiêu chí Given–When–Then phủ việc chặn xuất ngoại tuyến, xin quyết định mới, bằng chứng nhận hoàn và xử lý lệch tiền; nêu điều kiện đóng hồ sơ tổng hợp theo giả định quản trị của bài.

## Câu hỏi tự kiểm tra

1. Vì sao người ký nhận một kiện hỏng không nhất thiết là người chịu trách nhiệm gây hư hỏng?
2. Bằng chứng giao cho điểm giám định khác bằng chứng giao hàng cho người mua ở điểm nào?
3. Tại sao cần lưu cả thời điểm xảy ra, thời điểm thiết bị ghi nhận và thời điểm hệ thống nhận sự kiện?
4. Cùng một kiện được quét ở kho xuất rồi kho nhận có phải luôn là quét trùng không? Quy tắc cần xét những yếu tố nào?
5. Điều gì phải xảy ra với xác nhận khi danh sách bàn giao được thêm kiện sau khi hai bên đã ký?
6. Một chặng hoàn đã đủ bằng chứng vật lý có buộc hồ sơ sự cố và đầu việc COD phải đóng ngay không? Vì sao?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Hành động | Kết luận và căn cứ | Điều kiện tiếp theo |
|---|---|---|
| Chuyển T đến N | Được phép chuẩn bị và thực hiện trong phạm vi QD-21 v1 khi kiểm tra hiệu lực vẫn đạt tại lúc xuất | Ghi thực giao và xác nhận người vận chuyển; chỉ cập nhật bên giữ khi có mốc vật lý hợp lệ |
| Mở T tại M | Chặn vì quyền chuyển nguyên kiện không phải quyền mở | Xin phê duyệt quyền mở, phạm vi kiểm đếm và yêu cầu bằng chứng theo quy trình |
| Hoàn U | Chặn vì U không nằm trong phạm vi quyết định và mục đích hoàn chưa được duyệt | Có quyết định cho U, bên nhận hoàn và điều kiện xuất phù hợp trước khi lập lượt thực hiện |

T và U hiện vẫn do kho M giữ vì đề bài chưa có xuất thực tế. Không gán N hoặc người gửi đã giữ hàng chỉ do chọn hành động trên màn hình.

### Bài 2

Dự kiến 4, thực xuất 3, thực nhận tại R là 2, chưa xuất 1 là G; đã xuất nhưng chưa được nhận tại R là 1 là F.

| Kiện | Bên giữ đã xác nhận | Căn cứ |
|---|---|---|
| D | Điểm R | Đã nhận thực tế |
| E | Điểm R | Đã nhận thực tế; lần quét lặp không tạo chuyển giữ mới |
| F | Người vận chuyển, trên xe | Biên bản từ chối và xác nhận nơi giữ |
| G | Kho S | Chưa xuất |

Bản quét E có mã khác vẫn là trùng nghiệp vụ vì không có lần bàn giao mới, cùng kiện, lượt và loại mốc; không tăng thực nhận. F là hàng bị từ chối có vị trí và bên giữ đã biết, không tự coi là mất. Lưu tình trạng, lý do, chứng cứ hai bên; xin chỉ thị hợp lệ để nhận lại hoặc chuyển tiếp và lập mốc giao nhận thực tế tương ứng. Chỉ kết thúc ngoại lệ khi nơi nhận cuối, bên giữ và bằng chứng khép kín theo phương án được duyệt, không sửa R thành đã nhận F.

### Bài 3

- **(a) Số lượng:** Dự kiến 3, thực xuất 2, thực nhận Y là 1, chưa xuất 1 là C, đã xuất chưa được xác nhận tại Y là 1 là B. Các lần gửi lại không tạo kiện mới.
- **(b) Bên giữ:** Sau khi chuỗi khớp, A do Y giữ; C vẫn do X giữ. Với B, bên giữ cuối cùng đã xác định là người vận chuyển nhận từ X; vị trí hiện tại chưa xác minh, phải mở ngoại lệ truy tìm, không gán Y đã giữ hay tự kết luận mất chính thức.
- **(c) Yêu cầu sai:** Không nhận đủ ba kiện vì trái thực tế; BG-72 vẫn còn phần chưa xuất và phần chênh lệch. Không hoàn C theo QD-72 vì sai mục đích; cần quyết định hợp lệ cho C và lượt hoàn tương ứng nếu hướng này được phê duyệt.
- **(d) Sự kiện:** Ban đầu lưu bản nhận A với bằng chứng ở trạng thái chờ đối chiếu, không xóa và không tạo mốc xuất giả. Khi bản xuất đến và khớp thì xác nhận một chuỗi duy nhất. Các lần gửi lại cùng mã trả kết quả trước, không cộng số lượng; B vẫn là ngoại lệ riêng.

### Bài 4

| Chỉ tiêu | Giá trị |
|---|---|
| COD dự kiến ban đầu | 800.000 đồng |
| Đã thu có bằng chứng | 300.000 đồng |
| Đã nộp được xác nhận | 290.000 đồng |
| Lệch đã thu – đã nộp | 10.000 đồng |

Khoản 500.000 đồng của P-2 chưa thu, không phải khoản hoàn tiền và không phải khoản bù vào thiếu nộp 10.000 đồng.

Các tiêu chí chấp nhận mẫu:

1. **Given** thiết bị ngoại tuyến chỉ được ghi bằng chứng và giữ hàng, **When** người dùng yêu cầu xuất theo QD-90 v1, **Then** không cho xuất, không báo hoàn tất; vẫn ghi P-2 do V giữ và hiển thị yêu cầu kết nối để xác minh quyền. Việc tải sẵn quyết định không tạo quyền ngoại tuyến.
2. **Given** kết nối lại cho thấy v1 đã bị thu hồi trước lúc xuất, **When** người dùng tạo lệnh mới, **Then** chặn dùng v1 và chuyển xin quyết định hợp lệ cho đúng mục đích, phạm vi, nơi nhận; lưu v1 cùng lịch sử thu hồi thay vì sửa nó thành quyết định hoàn.
3. **Given** sau này có quyết định hoàn hợp lệ cho P-2 và đã xuất theo lượt mới, **When** người gửi xác nhận thực nhận cùng bằng chứng tình trạng, **Then** chỉ kết thúc chặng hoàn của P-2; giữ liên kết vận đơn gốc và không tạo hoàn tiền 500.000 đồng chưa thu.
4. **Given** đã thu 300.000 đồng, đã nộp 290.000 đồng và không có khấu trừ được duyệt, **When** đối soát, **Then** mở lệch 10.000 đồng với người phụ trách và bằng chứng; không bù bằng COD chưa thu, không dùng trạng thái hỏng để sửa số tiền đã thu.
5. **Given** chặng hoàn đã khép kín nhưng lệch tiền chưa xử lý, **When** đề nghị đóng hồ sơ tổng hợp, **Then** kiểm tra điều kiện đóng đã duyệt. Theo giả định quản trị của bài, chỉ đóng khi đầu việc được giải quyết hoặc chuyển giao rõ người chịu trách nhiệm theo chính sách; không đóng chỉ vì có dự định hoàn.

Các tiêu chí tách quyền hành động, xác nhận vật lý và đối soát nên không che phần việc còn mở bằng một trạng thái chung.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Chữ ký nhận chứng minh phạm vi và tình trạng thực nhận, cùng việc chuyển giữ theo quy trình. Kết luận ai gây thiệt hại cần bằng chứng và thẩm quyền khác, nên không được biến xác nhận giữ hàng thành thừa nhận lỗi.
2. Khác mục đích, bên nhận, lượt và phạm vi được xác nhận. Điểm giám định nhận để đánh giá, không thay người mua xác nhận giao thành công; nhầm hai loại bằng chứng sẽ làm sai trạng thái giao và COD.
3. Ba mốc giúp phân biệt hành động vật lý, việc ghi cục bộ và độ trễ đồng bộ. Chỉ sắp theo thời điểm máy chủ nhận có thể đảo ngược xuất–nhận; đồng hồ thiết bị cũng cần được đối chiếu với chứng từ và quan hệ nghiệp vụ, không tin tuyệt đối một dấu thời gian.
4. Không. Xuất và nhận là hai loại mốc khác nhau trong chuỗi hợp lệ. Cần xét mã sự kiện để nhận biết gửi lại, rồi xét mã kiện, lượt, loại mốc và chứng cứ có bàn giao mới hay không để phát hiện trùng nghiệp vụ.
5. Chữ ký cũ chỉ bao phủ danh sách phiên bản đã ký. Phần thêm phải được xác nhận phù hợp theo quy trình, lưu liên kết phiên bản trước và sau; không âm thầm làm chữ ký cũ bao gồm kiện mới.
6. Không. Chặng hoàn trả lời hàng đã được bên đích nhận chưa; sự cố còn có thể thiếu báo cáo, quyết định tiếp hoặc tiền chưa khớp. Từng đầu việc đóng theo điều kiện riêng, và phần còn mở phải có người chịu trách nhiệm rõ ràng.

</details>

## Checklist nghiệm thu

- [ ] Truy từ mỗi kiện ảnh hưởng đến đúng đơn, vận đơn gốc/hoàn, lần giao và sự cố; kiện không ảnh hưởng không đổi trạng thái sai.
- [ ] Mỗi hành động xuất kiểm tra đúng mục đích, phạm vi, bên nhận, phiên bản và hiệu lực quyết định; báo cáo giám định không thay quyết định.
- [ ] Dự kiến, thực xuất, thực nhận, chưa xuất và chênh lệch đối chiếu được theo cùng cấp hàng, đơn vị tính và lượt.
- [ ] Từng phần hàng có vị trí và bên giữ hoặc bên giữ cuối cùng đã biết; từ chối nhận không làm mất người theo dõi.
- [ ] Giao/nhận một phần chỉ cập nhật phần có bằng chứng; không tự kết luận mất đối với phần chưa được xác nhận.
- [ ] Gửi lại cùng mã sự kiện và quét trùng nghiệp vụ không tăng số nhận; quét xuất–nhận hợp lệ không bị chặn nhầm.
- [ ] Nhận đến trước xuất được lưu chờ đối chiếu, không bị xóa hay tạo xuất giả; các mốc thời gian và kết quả xác minh được lưu.
- [ ] Ngoại tuyến phân biệt lưu thiết bị, đồng bộ và chấp nhận; thao tác không có quyền bị chặn, việc chuyển giữ được phép vẫn lưu thực tế.
- [ ] Quyết định bị thay thế giữ lịch sử phần đã thực hiện và chặn phần chưa được phép; có xác nhận chỉ thị cho người đang giữ hàng.
- [ ] Chứng từ nhận và chữ ký gắn đúng danh sách phiên bản cố định; thay đổi phạm vi có xác nhận mới và không chia sẻ dữ liệu ngoài nhu cầu được duyệt.
- [ ] Bảng kê COD đối chiếu được đã thu, đã nộp, chưa thu và khoản hoàn thực tế; lệch tiền có người xử lý, không tự bù bằng hàng hoàn.
- [ ] Đóng lượt, đóng chặng hoàn và đóng sự cố có điều kiện riêng; các báo cáo, bằng chứng và đầu việc tồn không bị bỏ qua khi đóng.

## Tài liệu tham khảo

- [GS1 – Global Traceability Standard](https://www.gs1.org/): Tra cứu theo tên chuẩn tại cổng chính thức để thiết kế sự kiện truy vết và dữ liệu tối thiểu qua từng điểm chuyển giữ hàng; áp dụng vào mã kiện, nơi giữ và liên kết bàn giao.
- [GS1 – EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/standards): Tra cứu bộ chuẩn EPCIS/CBV về ghi nhận sự kiện theo đối tượng, thời gian, vị trí và bối cảnh nghiệp vụ; tham khảo khi tách sự kiện quét gốc khỏi trạng thái tổng hợp, không bắt buộc triển khai công nghệ này.
- [ISO – ISO 9001:2015, mục 8.7: Control of nonconforming outputs](https://www.iso.org/): Tra cứu theo tên và mục chuẩn tại cổng ISO về kiểm soát đầu ra không phù hợp, quyết định xử lý và thông tin dạng văn bản; dùng đối chiếu kiểm soát hàng hỏng theo phạm vi được phê duyệt, không coi đây là quy định thời hạn khiếu nại hay bồi thường.
