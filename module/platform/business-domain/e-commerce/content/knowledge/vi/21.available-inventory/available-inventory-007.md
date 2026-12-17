# Xác định khả năng bán khi một sản phẩm có thể lấy từ nhiều kho

> **Trọng tâm bài học:** Xác định khả năng nhận đủ một giỏ bằng phương án cấp phát từ các nguồn độc lập, đủ điều kiện và thỏa giới hạn tách giao. **Nguyên tắc cốt lõi:** Có hàng trong mạng không đồng nghĩa có quyền cam kết; chỉ chấp nhận khi bằng chứng nguồn và các điều kiện bắt buộc đã được xác minh, không dùng đổi kho để tự đổi giá hoặc nhân đôi tác động.

## Mục tiêu học tập

- Phân biệt tồn toàn mạng, khả dụng tại nguồn, phương án khả thi và quyền giữ đã có hiệu lực.
- Lọc kho theo biến thể, chủ hàng, địa chỉ, hình thức nhận và mốc giao của đúng bản xác nhận mua.
- Lập phân bổ cho giỏ nhiều dòng theo giới hạn tách, nguồn dùng chung và hạn mức chung mà không đếm hai lần.
- Đối chiếu tồn theo kho và thu ròng khi tách giao, trả khác kho, gửi lại hoặc mất phản hồi.
- Viết tiêu chí nghiệm thu cho cạnh tranh nguồn cuối và điều phối lại mà không phá cam kết đã chấp nhận.

## 1. Câu hỏi đúng không phải là “toàn hệ thống còn bao nhiêu?”

Một sản phẩm còn 20 chiếc trong mạng lưới không có nghĩa cửa hàng được nhận đơn 3 chiếc của mọi khách. Hàng có thể nằm ở kho không phục vụ địa chỉ đó, thuộc chủ hàng khác, đã được giữ cho đơn trước, không còn kịp chuyến giao đã hứa hoặc chỉ được bán ở một kênh nhất định. Ngược lại, không kho nào có đủ 3 chiếc vẫn có thể nhận đơn nếu chính sách cho phép lấy 1 chiếc ở kho thứ nhất và 2 chiếc ở kho thứ hai.

Trong phân tích nghiệp vụ thương mại điện tử, **khả năng bán từ nhiều kho là khả năng dựng được ít nhất một phương án thực hiện hợp lệ cho đúng yêu cầu mua và cam kết giao**, không phải phép cộng tồn kho ở đầu sản phẩm.

Một kết luận hữu ích cần trả lời đồng thời:

- Khách muốn mua đúng biến thể nào, bao nhiêu và giao đến đâu?
- Kho nào đủ điều kiện tham gia ở thời điểm xét?
- Được tách một dòng, tách toàn đơn hoặc tách lịch giao đến mức nào?
- Có phương án phân bổ số lượng không dùng trùng cùng một nguồn hàng không?
- Phương án đó giữ được giá, ưu đãi, phí và thời hạn khách đã xác nhận không?
- Đã giữ được quyền trên hàng thật hay mới tính từ một bản xem tồn?

Bài học tập trung vào cách BA xác định quy tắc, dữ liệu đầu ra và tiêu chí nghiệm thu cho các câu hỏi trên. Các số liệu, mã hàng, phí và thời hạn trong ví dụ là giả định học tập đã được nêu tại từng ca; không phải chính sách chung của mọi nhà bán.

## 2. Phân biệt bốn tầng trước khi cộng số lượng

### 2.1. Tồn của kho, tồn đủ điều kiện và khả năng nhận đơn

| Tầng | Câu hỏi nghiệp vụ | Một con số ở tầng này chưa chứng minh điều gì? |
| --- | --- | --- |
| Tồn vật lý theo kho | Hàng đang ở đâu theo nguồn ghi nhận? | Chưa chứng minh được phép bán hoặc chưa có người khác giữ |
| Khả dụng tại nguồn | Phần nào còn được phân cho một yêu cầu mới theo mô hình tồn đã thống nhất? | Chưa chứng minh kho giao được đến địa chỉ của khách |
| Nguồn đủ điều kiện cho yêu cầu | Nguồn nào thỏa hàng hóa, địa chỉ, kênh và cam kết thời gian? | Chưa chứng minh có thể ghép đủ cả giỏ theo giới hạn tách |
| Khả năng nhận đơn | Có một phương án thỏa toàn bộ ràng buộc không? | Chưa chứng minh phương án đã được giữ thành công tại lúc chốt |

Không trừ giữ chỗ hai lần. Nếu hệ thống kho đã trả `available` là số ròng sau giữ và mức bảo vệ thì dùng đúng ý nghĩa số ròng đó; không lại lấy `available - reserved`. Nếu nguồn trả tồn gộp, hợp đồng dữ liệu phải chỉ rõ những phần cần loại và bảo đảm chúng không chồng lấn.

### 2.2. Kho, địa điểm hiển thị và nguồn sở hữu không phải luôn là một

Một doanh nghiệp có thể có kho vật lý, kho ảo cho kênh trực tuyến, điểm nhận tại cửa hàng và vị trí của đối tác. Hai dòng dữ liệu có tên khác nhau vẫn có thể trỏ tới cùng một bể hàng vật lý. Cộng chúng như hai nguồn độc lập sẽ bán cùng một chiếc hai lần.

Ngược lại, hai chủ hàng dùng cùng địa chỉ kho chưa chắc được dùng chung hàng. Kho ở hai pháp nhân khác nhau cũng không tự trở thành nguồn thay thế hợp lệ chỉ vì khoảng cách gần. Cần xác định phạm vi người bán, quyền sử dụng hàng, chứng từ và luồng chuyển giao được cho phép.

Định nghĩa ít nhất ba danh tính:

- **Địa điểm vận hành:** nơi cất, lấy hoặc bàn giao hàng.
- **Bể nguồn có thể cấp phát:** tập hàng độc lập mà quyền giữ và số dư được kiểm soát.
- **Chủ thể chịu cam kết:** người bán/pháp nhân chịu trách nhiệm với giao dịch.

Nếu một kho ảo và kho thật dùng chung bể nguồn, chúng là hai cách nhìn của một nguồn, không phải hai số hạng có thể cộng.

### 2.3. Có hàng ở kho khác khác với được phép chuyển kho

“Lấy từ kho B giao thẳng cho khách” và “chuyển từ B về A rồi A giao” là hai phương án khác nhau. Phương án chuyển kho cần thời gian, năng lực tiếp nhận, lịch vận chuyển và dấu vết hàng đang đi. Không được coi hàng ở B là hàng đã sẵn sàng ở A.

Nếu muốn dùng hàng đang chuyển hoặc sắp nhập, phải lập khả năng đáp ứng theo ngày có căn cứ, tách khỏi hàng sẵn giao. Việc khách chấp nhận chờ cũng là dữ kiện của cam kết, không phải một cách làm đẹp con số khả dụng hiện tại.

## 3. Lập tập kho đủ điều kiện theo đúng yêu cầu mua

Một danh sách “kho đang hoạt động” chưa đủ làm đầu vào chọn nguồn. Mỗi yêu cầu cần được đánh giá trong ngữ cảnh cụ thể.

### 3.1. Bộ lọc nguồn

| Nhóm điều kiện | Câu hỏi cần chốt | Ví dụ nguồn bị loại |
| --- | --- | --- |
| Đúng hàng | Có đúng SKU, biến thể, đơn vị bán và quy cách đã chọn không? | Còn áo đỏ nhưng khách xác nhận áo xanh |
| Quyền bán | Nguồn có phục vụ đúng người bán, kênh, loại đơn không? | Hàng chỉ dành cho cửa hàng trực tiếp |
| Chất lượng | Phần hàng còn đủ điều kiện xuất không? | Hàng chờ kiểm tra hoặc lô bị khóa |
| Tuyến giao | Có dịch vụ hợp lệ đến địa chỉ hiện tại không? | Không có tuyến cho vùng đảo của khách |
| Thời gian | Kịp mốc chuẩn bị, bàn giao và ngày hứa không? | Còn hàng nhưng đã qua giờ nhận đơn của chuyến cần dùng |
| Hình thức nhận | Có hỗ trợ giao nhà, nhận tại quầy hoặc giao hẹn không? | Kho chỉ phục vụ giao nhà, không cho khách tới lấy |
| Khả năng xử lý | Có nhận thêm công việc theo quy tắc năng lực không? | Kho tạm ngừng xuất hàng trong kiểm kê |
| Điều kiện của giỏ | Có đáp ứng giới hạn tách, hàng đi cùng và các ràng buộc chung không? | Một món cần vận chuyển riêng nhưng khách không chọn phương án đó |

Không nhất thiết biến mọi điều kiện thành trừ một số lượng tồn. Ví dụ, kho còn hàng nhưng tuyến không phù hợp thì nguồn đó bị loại khỏi yêu cầu này; số tồn của nó không vì thế giảm cho mọi khách khác.

### 3.2. Thời điểm kiểm tra là một phần của kết quả

Kết quả phải gắn với địa chỉ hoặc vùng giao, phiên bản giỏ, kênh, thời điểm và mốc hứa. Khách đổi địa chỉ có thể làm tập kho đủ điều kiện thay đổi dù số lượng hàng không đổi. Khách đổi từ giao tiêu chuẩn sang giao trong ngày cũng có thể làm phương án trước mất hiệu lực.

Cần chốt cách xử lý khi thay đổi xảy ra ở ba mốc:

1. **Trước xác nhận mua:** tính lại phương án và báo giá theo dữ kiện mới.
2. **Trong lúc chốt:** xác minh lại những điều kiện cần thiết; nếu không giữ được, trả kết quả rõ, không âm thầm nhận đơn thiếu căn cứ.
3. **Sau khi đã chấp nhận:** điều phối lại trong giới hạn cam kết; nếu cần đổi phí, ngày hứa hoặc phạm vi giao thì đi qua luồng thay đổi có thẩm quyền, không coi là một phép tính giỏ mới.

### 3.3. “Không biết” khác “bằng không”

Khi một kho mất kết nối, không nên ghi kho đó hết hàng nếu chỉ thiếu dữ liệu. Có thể không dùng nguồn chưa xác minh để nhận cam kết mới, nhưng lý do đầu ra phải phân biệt `chưa xác minh được nguồn` với `không đủ hàng`.

Chính sách dùng số tồn đã lưu gần nhất cần được mô tả bằng mức rủi ro, tuổi dữ liệu, phạm vi sản phẩm và điểm kiểm tra lại. Một số tồn mới vài giây cũng không loại bỏ cạnh tranh giữa hai người mua.

## 4. Chốt chính sách tách trước khi xác định khả năng bán

Hai hệ thống có cùng số tồn vẫn có thể trả kết quả nhận đơn khác nhau vì chính sách tách khác nhau. BA cần hỏi đúng cấp áp dụng.

| Chính sách | Ý nghĩa | Hệ quả khi không kho nào đủ một dòng 2 chiếc |
| --- | --- | --- |
| Toàn đơn một kho | Tất cả dòng phải lấy tại cùng một nguồn hợp lệ | Không nhận nếu không có một kho đủ toàn giỏ |
| Mỗi dòng một kho | Các dòng có thể ở các kho khác nhau, nhưng một dòng không chia nguồn | Dòng đó không được nhận đủ 2 bằng cách lấy mỗi kho 1 |
| Cho chia số lượng trong dòng | Một dòng có thể có nhiều phân bổ nguồn | Có thể nhận nếu ghép đủ và thỏa giới hạn còn lại |
| Cho chia theo ngày hứa | Một phần giao trước, phần khác giao sau với cam kết rõ | Chỉ nhận phương án khách đã thấy và chấp thuận |
| Cho nhận một phần yêu cầu | Khách đồng ý giảm số lượng hoặc bỏ dòng theo quy trình | Phải có xác nhận phạm vi mới, không gọi là đã nhận đủ giỏ ban đầu |

Các giới hạn khác có thể đi kèm: tối đa số nhóm giao, yêu cầu món quà đi cùng, cấm chia bộ niêm phong, chỉ một điểm nhận hàng hoặc tổng phí không vượt báo giá. Phải kiểm tra chúng cùng phương án, không kiểm từng SKU rồi kết luận cả đơn bán được.

**Kho không đồng nghĩa tuyệt đối với kiện hay nhóm giao.** Một kho có thể tạo nhiều kiện vì kích thước hoặc dịch vụ; hai kho cũng có thể qua điểm gom theo một luồng riêng. Nếu chính sách giới hạn “tối đa hai kiện”, không được thay bằng “tối đa hai kho” mà chưa chứng minh cách ánh xạ. Trong ca chính ở mục 8, giả định mỗi kho được chọn tạo đúng một nhóm giao và không có điểm gom.

## 5. Mô hình hóa một phương án cấp phát hợp lệ

### 5.1. Hạt dữ liệu là dòng và phần số lượng

Một dòng đặt mua 3 chiếc áo vẫn là một dòng thương mại dù được lấy từ hai kho. Cần các bản phân bổ dưới dòng để biết 1 chiếc từ đâu, 2 chiếc từ đâu, giữ bằng quyền nào và chuyển sang thực hiện nào.

| Đối tượng | Nội dung tối thiểu | Không nên dùng thay cho |
| --- | --- | --- |
| Dòng đã xác nhận | Mã dòng, đúng biến thể, số lượng, căn cứ giá và ưu đãi | Một SKU tổng hợp không có phạm vi giao dịch |
| Phương án nguồn | Phiên bản phương án, dữ kiện áp dụng, giới hạn tách và cam kết | Bằng chứng đã giữ hàng thành công |
| Phân bổ nguồn | Dòng, nguồn độc lập, số lượng, mốc cần có và nhóm giao dự kiến | Một dòng đơn mới tự có giá riêng |
| Quyền giữ | Mã quyền, nguồn, lượng, hạn hiệu lực, trạng thái và chủ sở hữu | Số tồn hiển thị tại lúc xem sản phẩm |
| Thực hiện | Lượng đã giao việc, xuất, bàn giao, giao thành công và ngoại lệ | Quyền giữ còn treo sau khi hàng đã xuất |

### 5.2. Các bất biến cần đọc được bằng nghiệp vụ

Khi chỉ nhận đủ đơn và không cho nợ hàng, một phương án cần thỏa:

```text
Với mỗi dòng:
  Tổng số lượng cấp từ mọi nguồn = số lượng khách xác nhận.

Với mỗi nguồn độc lập và SKU:
  Tổng lượng mới cấp cho các dòng dùng cùng nguồn
  không vượt phần nguồn còn cấp được tại lúc quyết định.

Với mỗi phần số lượng:
  Chỉ một quyền giữ hiệu lực bảo vệ cùng nhu cầu tại cùng thời điểm.

Với toàn phương án:
  Mọi nguồn đều đủ điều kiện;
  giới hạn tách, thời gian và phí đều được đáp ứng.
```

Nếu hai dòng trong giỏ cùng dùng một SKU hoặc cùng dùng linh kiện của combo, chúng cạnh tranh trên cùng bể nguồn. Không được kiểm từng dòng như thể dòng kia không tồn tại. Tương tự, hạn mức bán của kênh hay người bán là ràng buộc chung, không nhân bản theo từng kho.

### 5.3. Có thể dùng ký hiệu để làm rõ, không dùng công thức che chính sách

Gọi `q_i` là lượng của dòng i; `x_iw` là lượng phân cho dòng i từ nguồn w; `A_kw` là khả dụng ròng của SKU k tại nguồn w. Khi các nguồn thực sự độc lập, cùng đơn vị tính và cùng mốc thời gian:

```text
Với mỗi dòng i: tổng_w(x_iw) = q_i.
Với mỗi SKU k, nguồn w: tổng_i_cùng_SKU_k(x_iw) <= A_kw.
Nếu w không đủ điều kiện cho i: x_iw = 0.
Mọi x_iw là số lượng hợp lệ theo đơn vị bán.
```

Các điều kiện trên là cần nhưng chưa đủ nếu còn giới hạn số nhóm, cấm chia dòng, lịch giao hoặc năng lực đóng gói. Nếu đơn vị bán là thùng 6 thì không phân 1 chiếc từ một nguồn khi nghiệp vụ không cho mở thùng. Nếu nguồn đã báo số ròng theo kênh, cần biết hạn mức kênh có còn phải áp ở cấp chung hay không.

BA không cần lựa chọn thuật toán tối ưu trong bài này. Đầu ra cần có ví dụ đạt và không đạt đủ rõ để đội kỹ thuật triển khai mà không tự phát minh chính sách.

## 6. Tách quyết định “bán được” khỏi quyết định “chọn kho nào”

**Tính khả thi** trả lời có phương án hợp lệ hay không. **Xếp hạng nguồn** chọn một phương án trong số đó theo ưu tiên kinh doanh. Một thứ tự chọn kho tốt không được hợp thức hóa phương án vi phạm điều kiện cứng.

Thứ tự ra quyết định tham chiếu:

1. Loại nguồn không đủ điều kiện.
2. Tìm các phương án đủ lượng theo giới hạn tách và cam kết.
3. Nếu không có, trả lý do và các lựa chọn thực sự khả thi.
4. Nếu có, xếp hạng theo chính sách đã chốt.
5. Giữ quyền nguồn; chỉ công nhận ở điểm chấp nhận đã được định nghĩa.

| Loại quy tắc | Ví dụ | Có được hy sinh để giảm chi phí không? |
| --- | --- | --- |
| Điều kiện cứng | Đúng hàng, đúng chủ hàng, ngày hứa bắt buộc, không vượt nguồn | Không |
| Ưu tiên | Ít nhóm giao hơn, gần hơn, giảm chi phí vận chuyển nội bộ | Có thể đổi thứ tự giữa các phương án đều hợp lệ |
| Quy tắc phân xử | Cùng mức ưu tiên thì theo thứ tự kho được quản trị | Phải ổn định và giải thích được; không làm tăng nguồn |
| Chính sách thương mại | Khách trả bao nhiêu, có cần xác nhận đổi ngày không | Chỉ thay qua luồng có căn cứ, không ẩn trong tối ưu nguồn |

Ví dụ, “ưu tiên kho gần nhất” không đủ: kho gần có 1 chiếc, kho xa có 2, khách mua 2 và cấm chia dòng. Chọn kho gần trước rồi báo thiếu sẽ từ chối sai khi kho xa vẫn kịp cam kết. Ngược lại, thêm kho xa để đủ lượng nhưng làm trễ ngày hứa là nhận sai, không phải tối ưu thành công.

## 7. Từ phương án xem tồn đến quyền nhận đơn

### 7.1. Kết quả kiểm tra không tự khóa hàng

Một màn hình có thể hiển thị “còn 2” từ phương án vừa tính. Trong lúc khách nhập thông tin, người khác có thể giữ mất một chiếc. Điểm chấp nhận cần xác minh và cấp quyền nhất quán cho lượng nguồn thực tế, không chỉ kiểm lại tổng số hiện trên màn hình.

Luồng nghiệp vụ tham chiếu:

```mermaid
flowchart TD
    A["Nhận danh tính và bản xác nhận mua"] --> B{"Đã có quyết định cho cùng nội dung?"}
    B -- Có --> C["Khôi phục kết quả và không giữ thêm"]
    B -- Chưa --> D["Lọc nguồn độc lập đủ điều kiện"]
    D --> E["Lập phương án theo lượng, tách, ngày hứa và phí"]
    E --> F{"Có phương án hợp lệ?"}
    F -- Không --> G["Trả lý do hoặc lựa chọn đã kiểm chứng"]
    F -- Có --> H["Giữ quyền nguồn theo phương án"]
    H --> I{"Đủ bằng chứng nguồn và điều kiện chấp nhận?"}
    I -- Chưa rõ --> J["Đối soát tác động gốc, không giữ độc lập lần hai"]
    I -- Không đạt xác định --> K["Phục hồi hoặc bù phần đã thực hiện"]
    I -- Đạt --> L["Chấp nhận một đơn, lưu quyết định và các quyền"]
    L --> M["Trả kết quả có thể khôi phục sau mất phản hồi"]
```

Điều kiện chấp nhận có thể khác theo mô hình trả trước, COD hoặc quyền thu trước rồi thu sau, nhưng phải chỉ rõ. Không coi “đã mở trang thanh toán” hoặc “đã thu tiền” là bằng chứng mọi kho đã giữ đủ.

### 7.2. Chỉ giữ được một phần phương án

Nếu đã giữ 1 chiếc ở W1 nhưng W2 không giữ được phần còn lại, hệ thống chưa có cơ sở nói đã nhận đủ yêu cầu. Có thể:

- Thử một phương án khác trong cùng phạm vi giá và cam kết đã được phép, đồng thời quản lý rõ quyền cũ và mới.
- Đợi kết quả chưa rõ nếu nguồn chưa xác nhận, thay vì tạo quyền giữ mới độc lập.
- Giải phóng phần đã giữ khi quyết định không chấp nhận, có bằng chứng chống giải phóng lặp.
- Đề nghị khách xác nhận một phạm vi mua khác nếu quy trình cho phép.

Không để khách nhìn “thất bại” nhưng quyền giữ vẫn chiếm hàng vô thời hạn. Cũng không giải phóng quyền của một đơn đã được chấp nhận chỉ vì bản tin thành công đến chậm.

### 7.3. Gửi lại và thay đổi phương án

Cùng danh tính lần xác nhận, cùng nội dung được gửi lại phải khôi phục quyết định của lần mua đó; không tạo thêm đơn hoặc giữ lại cả hai kho. Nếu nội dung đổi từ 2 áo sang 3 áo dưới cùng danh tính, cần trả xung đột theo hợp đồng, không sửa ngầm cam kết đã hình thành.

Nếu chuyển nguồn để thực hiện cùng đơn, phải ghi quan hệ thay thế và lượng nào được chuyển. Tổng quyền mới không được cộng chồng với quyền cũ như hai nghĩa vụ giao độc lập. Trong thời gian chuyển, có thể cần giữ nguồn đích trước khi thả nguồn cũ để bảo vệ cam kết, nhưng phải nhận diện đó là quyền thay thế có kiểm soát, không hiển thị hai phần cùng có hiệu lực để xuất hai lần.

## 8. Ví dụ hoàn chỉnh: đủ toàn mạng nhưng chỉ một kiểu tách bán được

### 8.1. Dữ kiện và quy ước

Khách đặt O-2107 giao đến vùng D, trong lịch mà W1 và W2 đều kịp phục vụ. W3 còn hàng nhưng không có tuyến đến D theo dịch vụ khách chọn. Không cho nợ hàng hoặc thay biến thể. Số liệu đều là chiếc; các phần loại trừ, giữ của đơn khác và mức bảo vệ không chồng lấn.

| Kho, SKU | Vật lý | Không được bán | Đã giữ cho nhu cầu khác | Mức bảo vệ riêng | Còn cấp được cho yêu cầu mới |
| --- | ---: | ---: | ---: | ---: | ---: |
| W1, áo A | 4 | 1 | 1 | 1 | 1 |
| W1, bình B | 1 | 1 | 0 | 0 | 0 |
| W2, áo A | 3 | 0 | 1 | 1 | 1 |
| W2, bình B | 3 | 0 | 1 | 1 | 1 |
| W3, áo A | 5 | 0 | 0 | 0 | 5, nhưng bị loại với địa chỉ D |
| W3, bình B | 2 | 0 | 0 | 0 | 2, nhưng bị loại với địa chỉ D |

Trong bảng này, cột cuối của từng nguồn được tính từ bốn cột trước. Khi nhận dữ liệu ròng tương đương từ kho, không trừ lại giữ và mức bảo vệ.

Giỏ khách xác nhận:

| Dòng | SKU, lượng | Đơn giá | Tiền trước giảm | Giảm được phân bổ đã chốt | Tiền hàng thực trả |
| --- | --- | ---: | ---: | ---: | ---: |
| L1 | Áo A, 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Bình B, 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng | 3 chiếc | — | 800.000 | 80.000 | 720.000 |

Ưu đãi của ca được giữ nguyên theo bản xác nhận, không xét lại khi tách kho hoặc trả một phần. Mỗi áo thực trả 270.000 đồng. Báo giá cho khách có **một phí giao cấp đơn 30.000 đồng**, dù thực hiện từ hai kho; phần chi phí phát sinh còn lại do người bán chịu. Tổng khách phải trả là **750.000 đồng**. Phí giao không hoàn trong nhánh trả một áo của ca này. Không có thuế hoặc phụ phí bổ sung ngoài số đã nêu.

### 8.2. Ba chính sách cho ba kết quả khác nhau

| Chính sách xét với đúng giỏ trên | Kết quả | Lý do |
| --- | --- | --- |
| Toàn đơn một kho | Không đủ điều kiện nhận đủ | W1 thiếu B và thiếu 1 A; W2 thiếu 1 A; W3 không hợp lệ |
| Mỗi dòng một kho, được tách giữa các dòng | Không đủ điều kiện nhận đủ | L1 cần 2 A nhưng mỗi nguồn hợp lệ chỉ có 1 A |
| Cho chia L1 giữa hai kho, tối đa 2 nhóm giao | Có phương án hợp lệ tại lúc tính | W1 cấp 1 A, W2 cấp 1 A và 1 B; giả định mỗi kho một nhóm |

Không cộng 5 A của W3 vào khả năng phục vụ D. Cũng không kết luận dòng A chỉ mua tối đa 1 khi chính sách thứ ba đang áp dụng.

### 8.3. Phương án và quyền giữ được chốt

Chính sách thứ ba được chọn và đã hiển thị hai nhóm giao với ngày hứa phù hợp cho khách. Lần xác nhận PI-2107 có nội dung bất biến gồm các dòng, số lượng, địa chỉ, tổng 750.000 và phạm vi chia giao đã xác nhận.
Trong ca trả trước này, chỉ chấp nhận đơn khi cả ba quyền nguồn đã được xác minh còn hiệu lực và PAY-2107 đã thu thành công đúng 750.000 đồng; mất phản hồi không hủy quyết định đã chốt. Nếu chưa đủ bằng chứng tiền hoặc nguồn, chỉ được thể hiện đang xác minh, không báo đã chấp nhận.

| Phân bổ | Dòng, số lượng | Nguồn | Nhóm giao | Quyền giữ của O-2107 |
| --- | --- | --- | --- | --- |
| AL-1 | L1, 1 áo | W1 | F1 | H-1, 1 áo |
| AL-2 | L1, 1 áo | W2 | F2 | H-2, 1 áo |
| AL-3 | L2, 1 bình | W2 | F2 | H-3, 1 bình |

Sau khi ba quyền đã được xác minh còn hiệu lực tại điểm chấp nhận:

- O-2107 có một dòng L1 số lượng 2, không phải hai dòng tự tính lại giảm giá.
- Tổng quyền giữ của O-2107 là 2 A và 1 B. Các quyền giữ của nhu cầu khác trong bảng ban đầu vẫn tồn tại riêng.
- Khả dụng mới của A/W1, A/W2 và B/W2 đều bằng 0.
- Một khoản thu PAY-2107 thành công 750.000 được liên kết đúng đơn theo mô hình trả trước giả định của ca.
- Gửi lại PI-2107 cùng nội dung trả O-2107 và quyết định cũ; không tạo H-4, không trừ thêm lượt mã và không khởi tạo khoản thu độc lập.

### 8.4. Hai lần giao không thay lại tổng tiền

F1 giao 1 A; F2 giao 1 A và 1 B. Khi xuất thực tế, giảm tồn vật lý và kết chuyển quyền giữ tương ứng theo mô hình đã thống nhất. Không giảm vật lý mà vẫn giữ mãi cùng lượng ở `reserved`, vì như vậy sẽ trừ hai lần.

Nếu xét riêng các nguồn W1 và W2, bỏ qua mọi biến động không thuộc ca:

| Nguồn | Vật lý sau xuất O-2107 | Không được bán | Giữ của nhu cầu khác | Mức bảo vệ | Khả dụng mới |
| --- | ---: | ---: | ---: | ---: | ---: |
| A/W1 | 3 | 1 | 1 | 1 | 0 |
| A/W2 | 2 | 0 | 1 | 1 | 0 |
| B/W2 | 2 | 0 | 1 | 1 | 0 |

Gửi lại sự kiện xuất của F1 không được giảm vật lý A/W1 thêm một lần. Một lần thử giao lại cùng kiện cũng không đương nhiên là một lần xuất thêm từ kho.

Phí hai chuyến nội bộ không được tự cộng vào 750.000 mà khách đã xác nhận. Muốn thay đổi nghĩa vụ tiền phải có một thay đổi thương mại hợp lệ; điều phối nguồn đơn thuần không tạo quyền thu thêm.

### 8.5. Khách trả chiếc áo giao từ W1 về W2

R-1 nhận lại 1 áo thuộc AL-1/F1 tại W2. Điều này không đổi lịch sử: chiếc áo trước đây được xuất từ W1, nhưng nơi nhận trả hiện tại là W2. Truy vết phải giữ được cả hai.

1. W2 nhận áo chờ kiểm tra: vật lý A/W2 tăng từ 2 lên 3; lượng không được bán tăng từ 0 lên 1. Khả dụng vẫn `3 - 1 - 1 - 1 = 0`.
2. Kiểm tra đạt và quyết định đưa lại vào nguồn bán: lượng không được bán từ 1 về 0; vật lý vẫn 3. Khả dụng A/W2 trở thành 1.
3. Quyền hoàn được duyệt là 270.000 theo phần thực trả của áo, không phải 300.000 theo giá trước giảm hoặc giá danh mục hiện tại.
4. RF-1 hoàn thành công 270.000; nhận lại cùng thông báo không tạo khoản hoàn thứ hai.

Đối chiếu tiền cuối ca:

```text
Đã thu thành công:                         750.000
Đã hoàn thành công cho một áo:             270.000
Thu ròng:                                 480.000

Khách giữ một áo và một bình: 270.000 + 180.000 = 450.000
Phí giao không hoàn theo chính sách ca:               30.000
Tổng còn lại:                                        480.000
```

Nếu kiểm tra áo không đạt thì vẫn giữ ở phần không được bán; khả dụng không tăng. Việc có hoàn tiền hay không dựa trên quyết định hậu mãi và chính sách đã chốt, không suy trực tiếp từ khả năng bán lại của kho.

### 8.6. Nhánh cạnh tranh trên chiếc A cuối của W2

Xét một ca độc lập bắt đầu từ số dư trước O-2107, không cộng vào kết quả đã giao và trả phía trên. Một khách khác giữ được A/W2 trước khi PI-2107 hoàn tất giữ quyền. Khi đó, phương án W1 một A và W2 một A không còn thực hiện được.

Với giới hạn hiện có, không có nguồn hợp lệ khác và không cho nhận thiếu, nên PI-2107 không được chấp nhận đủ giỏ. Nếu H-1 ở W1 đã giữ trước đó, cần giải phóng hoặc tiếp tục quản lý nó theo quyết định phục hồi có hạn; không tuyên bố O-2107 đã xác nhận chỉ vì giữ được một phần.

Nếu khoản tiền 750.000 đến muộn sau quyết định không chấp nhận, không giành lại A/W2 của khách thắng hoặc tự mở lại giỏ. Ghi nhận khoản thu thật và xử lý một nghĩa vụ hoàn/đối soát theo chính sách thất bại; danh tính lần mua và các lần gửi lại vẫn trỏ về cùng kết quả. W3 vẫn không trở thành nguồn hợp lệ chỉ vì hệ thống đã nhận tiền.

### 8.7. Sản phẩm bàn giao và lý do thiết kế

Bảng dưới là bản quyết định đủ để đội sản phẩm, kho và kiểm thử cùng đối chiếu ca chính. Nhánh cạnh tranh ở 8.6 là ca thay thế, không cộng vào lịch sử giao và trả của bảng.

| Điểm quyết định | Đầu ra cần lưu | Điều kiện nghiệm thu |
| --- | --- | --- |
| Xác định phạm vi | PI-2107, giỏ 2 A và 1 B, vùng D, chia L1 tối đa hai nhóm, một phí giao 30.000 | Dữ kiện thay đổi phải được phát hiện; W3 không được đưa vào vì không có tuyến |
| Chấp nhận | O-2107; AL-1/H-1, AL-2/H-2, AL-3/H-3; PAY-2107 thành công 750.000 | Cả ba quyền còn hiệu lực và tiền đúng; gửi lại chỉ khôi phục một quyết định |
| Thực hiện | F1 xuất 1 A tại W1; F2 xuất 1 A và 1 B tại W2 | Tổng giao là 2 A và 1 B; quyền đã kết chuyển không tiếp tục trừ khả dụng; tổng tiền không đổi |
| Nhận trả | R-1 trỏ AL-1/F1 nhưng nơi nhận là W2; kết quả chờ/đạt/không đạt được lưu riêng | Vật lý tăng đúng W2; khả dụng chỉ tăng sau quyết định cho bán, không sửa lịch sử W1 |
| Hoàn và kết sổ | Quyền hoàn một áo 270.000; RF-1 thành công; thu ròng 480.000 | Một áo còn giữ 270.000 cộng bình 180.000 và phí 30.000 khớp thu ròng; bản tin lặp không đổi tổng |

Bốn lựa chọn thiết kế quan trọng:

1. **Phân bổ dưới dòng thương mại:** L1 vẫn là hai áo với giảm 60.000 đã chốt; AL-1/AL-2 giải thích nguồn và lần giao, không tạo hai dòng tính lại giá độc lập. Nhờ vậy hoàn một áo vẫn là 270.000.
2. **Kiểm tính khả thi trước xếp hạng:** W3 bị loại dù còn nhiều hàng; nguồn gần nhất không tự được chọn nếu thiếu lượng. Chỉ xếp hạng các phương án đã thỏa điều kiện cứng để không nhận sai hoặc từ chối sai.
3. **Tách phương án khỏi quyền thực tế:** kế hoạch AL không chứng minh H đã giữ được. Chỉ một phần giữ thất bại sẽ đi phục hồi/bù hoặc chờ xác minh, không làm xuất hiện một đơn “đã nhận đủ” không có nguồn bảo vệ.
4. **Tách lịch sử giao, nơi nhận trả và quyền tiền:** R-1 nhận tại W2 không hoàn lại hàng về W1; quyết định chất lượng không tự quyết tiền hoàn. Giữ ba bằng chứng giúp đối chiếu cả tồn và 480.000 thu ròng mà không sửa ngược lịch sử.

Với nhánh kiểm tra không đạt, bảng nhận trả vẫn chỉ tăng vật lý W2 và lượng không được bán; không được đánh dấu khả dụng tăng. Với nhánh cạnh tranh, đầu ra chấp nhận O-2107 trong bảng không tồn tại: giữ nguyên quyền khách thắng, xử lý phần đã giữ của PI-2107 và khoản tiền muộn theo đúng một hồ sơ thất bại. Đây là hai lý do cần lưu **kết quả từng quyết định**, thay vì chỉ có nhãn tổng “còn hàng”.

## 9. Điều phối lại sau chấp nhận mà không tạo nghĩa vụ giao trùng

Sau khi một kho bị ngừng xuất hoặc phát hiện hàng lỗi, có thể cần chuyển phần chưa thực hiện sang kho khác. Cần phân biệt:

| Tình huống | Cách nhìn đúng | Điều không được làm ngầm |
| --- | --- | --- |
| Chuyển phần chưa xuất sang nguồn thay thế vẫn kịp hứa | Thay phân bổ thực hiện, giữ liên kết và phiên bản | Nhân đôi lượng phải giao hoặc tính lại giá đã chốt |
| Nguồn mới chỉ kịp ngày muộn hơn | Thay đổi cam kết cần được xử lý theo quyền và chính sách | Ghi ngày mới rồi coi khách đã đồng ý |
| Kho gốc đã bàn giao hàng | Cần kiểm tra khả năng chặn/thu hồi và bằng chứng thực tế | Thả quyền rồi xuất thêm từ kho mới như thể chưa giao |
| Chỉ một phần số lượng cần chuyển | Tác động đúng phần chưa thực hiện | Chuyển cả dòng làm mất phần đã giao hợp lệ |
| Đối tác báo chưa rõ kết quả giữ hoặc xuất | Giữ trạng thái cần đối soát theo tác động gốc | Gửi tác động mới không liên kết để “thử cho chắc” |

Trạng thái trên giao diện nên tách “đang tìm nguồn thay thế”, “đã giữ nguồn mới” và “đã giao việc cho kho mới” nếu chúng dẫn tới quyền xử lý khác nhau. Một nhãn “đã chuyển kho” không giải thích được quyền nào còn hiệu lực và nơi nào được phép xuất.

Không sửa bản chụp giá khi đổi nguồn. Trường hợp thuế, loại hóa đơn hoặc chủ thể bán phụ thuộc nguồn phải được đưa vào điều kiện chọn nguồn và luồng thay đổi thương mại ngay từ đầu; không giả định mọi kho thay thế đều tương đương pháp lý và tài chính.

## 10. Dữ liệu trả ra cho khách, vận hành và hỗ trợ

### 10.1. Một kết quả khả năng bán cần có lý do và giới hạn

| Trường nghiệp vụ | Ví dụ | Mục đích |
| --- | --- | --- |
| Phạm vi yêu cầu | Phiên bản giỏ v7, vùng D, dịch vụ tiêu chuẩn | Tránh dùng kết quả của địa chỉ hoặc giỏ khác |
| Kết quả | Có phương án, không có phương án, chưa xác minh | Không ép mọi lỗi thành hết hàng |
| Lượng có thể cam kết | Đủ 2 A và 1 B với chia nguồn | Phân biệt số tối đa trưng bày với yêu cầu cụ thể |
| Cam kết thực hiện | Hai nhóm, khoảng ngày hứa đã xác nhận | Cho khách biết hệ quả của tách nguồn |
| Giá trị thương mại | 720.000 tiền hàng, 30.000 phí, tổng 750.000 | Không cộng phí theo suy đoán từ số kho |
| Độ hiệu lực | Kết quả kiểm tra hay quyền giữ còn hiệu lực | Không khiến khách tưởng xem tồn là đã có hàng |
| Lý do không đáp ứng | Không có một kho đủ dòng khi cấm chia dòng | Giúp chọn đúng phương án thay thế |
| Tham chiếu phục hồi | Danh tính lần xác nhận và đơn nếu đã hình thành | Khôi phục khi mất phản hồi mà không tạo trùng |

Khách thường không cần xem mã kho nội bộ, số tồn của mọi địa điểm hoặc chi phí vận chuyển của người bán. Có thể trình bày nhóm giao, mốc hứa và lựa chọn liên quan. Màn hình vận hành cần chi tiết nguồn và quyền giữ; hỗ trợ cần thấy quyết định gốc, lý do và lịch sử thay đổi trong đúng phạm vi được cấp quyền.

### 10.2. Các phương án thay thế phải có thật

Khi không có phương án, chỉ đưa lựa chọn đã kiểm chứng theo ngữ cảnh:

- Giảm số lượng cần khách xác nhận lại.
- Chọn ngày giao khác có nguồn tương lai được bảo đảm theo chính sách.
- Cho phép tách giao nếu hiện tại cấm và khách được chọn.
- Đổi hình thức nhận nếu có điểm phù hợp.
- Báo chưa thể xác nhận khi nguồn tạm thời không truy cập được.

Không tự thay biến thể, địa chỉ, chủ thể bán hoặc cam kết giao chỉ để chuyển kết quả thành “còn hàng”. Một lựa chọn có thể làm thay đổi phí, ưu đãi và tổng giỏ; phải đưa bản xác nhận mới rõ ràng trước khi hình thành lần mua mới.

## 11. Các trường hợp biên cần đưa vào đặc tả

### 11.1. Đủ từng SKU nhưng không có phương án chung

W1 chỉ có đủ A, W2 chỉ có đủ B, khách cần cả hai nhưng chọn nhận một lần tại một cửa hàng. Tổng tồn theo SKU đều đạt mà yêu cầu vẫn không khả thi. Không thể lấy kết quả kiểm riêng từng sản phẩm làm kết quả cho toàn giỏ.

### 11.2. Hai nguồn nhìn độc lập nhưng chung hạn mức

W1 và W2 mỗi kho còn 5 chiếc, nhưng kênh trực tuyến chỉ còn quyền nhận thêm 3 chiếc cho toàn mạng. Đơn 4 chiếc không được nhận theo chính sách hạn mức này, dù số tồn vật lý đủ. Phải kiểm cả nguồn hàng và tài nguyên dùng chung.

### 11.3. Nhiều kho cùng dùng hàng đang chuyển

Một lô 10 chiếc đang từ W1 đến W2 không được tính đồng thời là hàng sẵn cấp ở W1 và hàng sẵn cấp ở W2. Cần biết quyền sở hữu nguồn theo chặng, trạng thái không thể cấp và ngày có thể cam kết. Cùng một lô chỉ có thể bảo vệ một tập nghĩa vụ không vượt lượng thực được phép dùng.

### 11.4. Trả tại kho khác hoặc đổi chất lượng sau khi giữ

Nhận trả ở W2 không tự phục hồi khả dụng W1. Nếu lô đang giữ cho khách bị cách ly, chỉ đánh dấu nguồn không đủ điều kiện chưa giải quyết được cam kết đã nhận; còn phải tìm nguồn khác hoặc mở ngoại lệ. Không tiếp tục báo “đã giữ đủ” chỉ vì mã quyền cũ vẫn tồn tại.

### 11.5. Một nguồn thay thế cần thêm tiền vận chuyển

Có thể nhà bán tự chịu phần tăng để giữ cam kết cũ. Nếu yêu cầu khách trả thêm thì phải qua quy trình thay đổi được phép, nêu số tiền và kết quả khi khách không đồng ý. Không lấy nhãn “tối ưu kho” làm lý do tự trừ thêm tiền từ nguồn thanh toán cũ.

### 11.6. Giới hạn số nhóm và lịch cắt chuyến

Một phương án ba nguồn có thể đủ lượng nhưng vượt tối đa hai nhóm. Một phương án hai nguồn có thể hết khả năng giao trong ngày sau giờ cắt chuyến dù hàng vẫn còn. Kết quả phải dựa trên phiên bản dịch vụ và mốc đánh giá, không dùng một cờ `in_stock` cố định.

## 12. Tiêu chí nghiệm thu có thể kiểm chứng

1. **Lọc tuyến:** Cho trước W3 còn 5 A nhưng không phục vụ vùng D, khi khách tại D yêu cầu mua, thì W3 không được dùng để chứng minh đủ nguồn; số tồn của W3 vẫn giữ nguyên cho nhu cầu khác.
2. **Cấm chia dòng:** Cho trước W1 và W2 mỗi kho có 1 A, khi khách cần 2 A và một dòng phải lấy một kho, thì không trả đủ lượng chỉ nhờ tổng 2.
3. **Cho chia dòng:** Với cùng số liệu, khi cho chia dòng và các điều kiện giao đều đạt, thì có thể đề xuất W1 một A và W2 một A.
4. **Giới hạn nhóm:** Cho trước mỗi kho trong ca tạo một nhóm, khi chỉ cho một nhóm, thì phương án dùng hai kho không được chấp nhận.
5. **Nguồn chung:** Cho trước kho ảo và kho thật cùng trỏ một bể 1 A, khi tổng hợp, thì lượng nguồn độc lập vẫn là 1, không phải 2.
6. **Giỏ cạnh tranh nội bộ:** Cho trước hai dòng cùng cần A từ nguồn chỉ còn 1, khi kiểm cả giỏ, thì không cấp 1 cho mỗi dòng.
7. **Hạn mức kênh:** Cho trước nguồn vật lý đủ 4 nhưng hạn mức chung chỉ 3, khi yêu cầu 4, thì bị chặn hoặc đưa phương án mới đúng chính sách, không nhân hạn mức theo kho.
8. **Giá đã chốt:** Cho trước O-2107 đã xác nhận tổng 750.000, khi tách F1/F2 theo phương án đã cho phép, thì tổng và phân bổ ưu đãi không đổi.
9. **Cạnh tranh hàng cuối:** Cho trước chỉ còn một A/W2, khi hai lần mua khác nhau cạnh tranh, thì tổng quyền giữ mới hiệu lực trên nguồn đó không vượt 1.
10. **Giữ một phần thất bại:** Cho trước đã giữ ở W1 nhưng phần W2 thất bại xác định, khi không có phương án thay, thì không báo nhận đủ đơn; phần đã giữ có trạng thái và hướng giải quyết rõ.
11. **Kết quả chưa rõ:** Cho trước W2 chưa trả kết quả giữ, khi khách gửi lại cùng xác nhận, thì không tạo quyền giữ độc lập mới cho cùng tác động.
12. **Mất phản hồi:** Cho trước O-2107 đã được chấp nhận, khi gửi lại PI-2107 cùng nội dung, thì trả cùng đơn và không tạo thêm giữ, lượt ưu đãi hoặc khoản thu độc lập.
13. **Xuất lặp:** Cho trước F1 đã xuất 1 A, khi nhận lặp cùng tác động xuất, thì vật lý không giảm lần hai và không mở thêm quyền giữ.
14. **Trả khác kho:** Cho trước áo của F1 được nhận tại W2 chờ kiểm tra, khi ghi nhận nhận trả, thì tăng vật lý và phần chờ kiểm tra ở W2; khả dụng chưa tăng và lịch sử xuất W1 không đổi.
15. **Hoàn một phần:** Cho trước áo có thực trả 270.000 và đủ điều kiện hoàn theo ca, khi RF-1 thành công, thì thu ròng là 480.000; nhận lặp kết quả không hoàn thêm.
16. **Dữ liệu không sẵn:** Cho trước nguồn tồn chưa xác minh, khi không thể dựng phương án có căn cứ, thì trả kết quả chưa xác nhận được hoặc chính sách dự phòng đã định, không bịa số tồn bằng 0 hay hứa chắc còn hàng.

Các ca phải lưu được đầu vào, chính sách tách, phương án, quyền nguồn và kết quả từng sổ. Chỉ nhìn số lượng đơn hoặc một nhãn tổng không phát hiện được giữ trùng và thu trùng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách chỉnh cụ thể |
| --- | --- | --- |
| Cộng mọi kho đang có hàng | Nhận đơn từ nơi không giao được cho khách | Lọc nguồn theo yêu cầu trước rồi kiểm phương án |
| Cộng kho ảo và kho thật chung bể | Bán hai lần một nguồn vật lý | Nhận diện bể nguồn độc lập và giới hạn chung |
| Lấy tổng mạng làm lượng cam kết cho một kho | Hứa nhận tại quầy nhưng hàng nằm nơi khác | Chốt hình thức nhận và điều kiện chuyển/gom nếu có |
| Kiểm riêng từng dòng rồi kết luận cả giỏ | Hai dòng cùng dùng chiếc cuối | Kiểm tiêu thụ chung theo SKU, cấu phần và nguồn |
| Trừ giữ khỏi số đã ròng sau giữ | Báo hết hàng giả và từ chối sai | Thống nhất ý nghĩa dữ liệu gộp/ròng ở hợp đồng nguồn |
| Luôn chọn kho gần nhất trước | Bỏ lỡ kho khác đủ dòng hoặc tạo chia giao không cần thiết | Tìm phương án hợp lệ trước, xếp hạng sau |
| Coi hai kho là đúng hai kiện trong mọi ca | Vi phạm giới hạn giao hoặc tính phí sai | Mô tả ánh xạ nguồn–nhóm–kiện và giả định áp dụng |
| Giữ được một phần rồi báo đơn xác nhận đủ | Cam kết không có hàng bảo vệ | Định nghĩa điểm chấp nhận và luồng bù/phục hồi |
| Gửi lại là giữ lại từ đầu | Chiếm nguồn hoặc tạo khoản thu trùng | Khôi phục theo danh tính lần mua và từng tác động |
| Chuyển kho là sửa lại giá giỏ hiện tại | Thay quyền lợi của đơn cũ | Giữ bản giá gốc; thay đổi thương mại đi luồng riêng |
| Hàng về kho nào cũng tự cộng khả dụng ngay | Bán hàng chưa kiểm tra hoặc phục hồi sai nguồn | Ghi nơi nhận trả và tình trạng trước khi cho bán |
| Tiền đã thu thì lấy hàng của người thắng khác | Phá cam kết nguồn và tăng khiếu nại | Tách dòng tiền thật khỏi quyền hàng, xử lý nghĩa vụ hoàn/ngoại lệ |

## Bài thực hành

### Bài 1. Có đủ tổng nhưng có được chia không?

**Dữ kiện:** Nguồn K1 có 1 bình P, K2 có 2 bình P. Cả hai cùng phục vụ địa chỉ khách, kịp ngày và cùng chủ hàng; số đã là khả dụng ròng. Khách mua một dòng 3 bình. Không có nguồn tương lai hoặc hạn mức kênh khác.

**Yêu cầu:** Kết luận riêng ba chính sách: một dòng một kho; được chia dòng tối đa hai nhóm với giả định mỗi kho một nhóm; được chia dòng nhưng tối đa một nhóm và không có gom hàng. Với trường hợp đạt, lập phân bổ. Không đổi số lượng khách mua để làm kết luận đạt.

<details>
<summary>Tự đối chiếu bài 1</summary>

- Một dòng một kho: không có phương án vì K1 chỉ 1, K2 chỉ 2, không kho nào đủ 3.
- Chia dòng tối đa hai nhóm: có phương án K1 cấp 1 và K2 cấp 2, tổng bằng 3; mỗi nguồn không vượt số ròng và hai nhóm nằm trong giới hạn.
- Tối đa một nhóm, không gom: không có phương án. Việc cho chia dòng không xóa giới hạn số nhóm. Có thể đề nghị khách đổi phương thức nhận hoặc phạm vi mua theo quy trình, nhưng đó chưa phải nhận đủ yêu cầu hiện tại.

</details>

### Bài 2. Hai tên kho có tạo hai chiếc không?

**Dữ kiện:** K1-ONLINE báo 1 tai nghe H và K1-PHYSICAL cũng báo 1 H; hợp đồng nguồn xác nhận hai địa điểm dùng chung bể S1 với khả dụng 1. K2 có bể S2 độc lập, khả dụng 2 H nhưng không có tuyến đến vùng R. Khách tại R cần 2 H; cho chia nguồn.

**Yêu cầu:** Tính lượng từ các nguồn độc lập đủ điều kiện, kết luận khả năng nhận đủ và nêu hai bằng chứng cần giữ để giải thích vì sao phép cộng 1 + 1 + 2 sai. Không giảm tồn K2 cho khách vùng khác.

<details>
<summary>Tự đối chiếu bài 2</summary>

Nguồn đủ điều kiện chỉ có S1, khả dụng 1. Hai bản nhìn K1 không tạo hai bể hàng. S2 độc lập nhưng bị loại với R, nên không dùng để chứng minh nhận đủ 2. Không có phương án nhận đủ trong điều kiện ca.

Hai bằng chứng quan trọng là ánh xạ địa điểm K1-ONLINE/K1-PHYSICAL về cùng S1 và kết quả kiểm tuyến của K2 cho R tại mốc đánh giá. Số tồn K2 vẫn là 2 cho các yêu cầu có tuyến hợp lệ; “không dùng cho khách này” không phải xuất hoặc giữ hàng.

</details>

### Bài 3. Đổi kho nhận trả, giữ nguyên quyền tiền

**Dữ kiện:** Một đơn đã thu 550.000 gồm 2 áo cùng dòng, mỗi áo trước giảm 300.000, giảm cấp dòng 80.000 chia đều, phí giao 30.000 không hoàn. Mỗi áo thực trả 260.000. Một áo xuất từ K1 được nhận trả ở K2. Trước nhận trả, K2 có vật lý 5, không được bán 1, giữ nhu cầu khác 2, mức bảo vệ 1; các phần độc lập. Áo về phải chờ kiểm tra, sau đó có hai nhánh độc lập: đạt hoặc không đạt. Quyền hoàn một áo được duyệt 260.000 theo chính sách ca trong cả hai nhánh.

**Yêu cầu:** Lập số dư K2 trước nhận, khi chờ kiểm tra và sau từng nhánh. Tính thu ròng khi hoàn thành công. Nêu tác động khi nhận lặp cùng chứng từ nhận trả và cùng kết quả hoàn.

<details>
<summary>Tự đối chiếu bài 3</summary>

| Mốc | Vật lý K2 | Không được bán | Giữ khác | Mức bảo vệ | Khả dụng |
| --- | ---: | ---: | ---: | ---: | ---: |
| Trước nhận | 5 | 1 | 2 | 1 | 1 |
| Chờ kiểm tra | 6 | 2 | 2 | 1 | 1 |
| Nhánh đạt | 6 | 1 | 2 | 1 | 2 |
| Nhánh không đạt | 6 | 2 | 2 | 1 | 1 |

Hai nhánh chất lượng là lựa chọn thay thế, không thực hiện nối tiếp. K1 không tự tăng vật lý vì không phải nơi nhận. Lịch sử xuất từ K1 vẫn giữ.

Đã thu 550.000, hoàn 260.000 thì thu ròng 290.000, bằng áo còn giữ 260.000 cộng phí 30.000. Lặp cùng chứng từ không nhận thêm một áo; lặp cùng giao dịch hoàn không trừ thêm 260.000. Quyết định hoàn không tự chứng minh áo được bán lại.

</details>

### Bài 4. Một phương án, một nguồn thắng và một phản hồi mất

**Dữ kiện:** K1 có 1 A, K2 có 1 A và 1 B; tất cả là số ròng. Khách X xác nhận 2 A và 1 B với một danh tính mua PX, cho chia dòng tối đa hai nhóm, mỗi kho một nhóm. Tổng đã báo gồm phí là 900.000 và không tự đổi khi chọn nguồn. Khách Y chỉ cần 1 A của K2, với danh tính khác PY. Không có nguồn thay thế. Hai ca độc lập:

- Ca X: PX giữ được toàn bộ phương án và OX được chấp nhận nhưng phản hồi tới khách mất; PX được gửi lại cùng nội dung.
- Ca Y: PY đã giữ A/K2 hợp lệ trước khi PX hoàn tất. PX chỉ mới giữ A/K1; sau quyết định không chấp nhận PX, một khoản thu 900.000 của PX được xác minh thành công muộn.

**Yêu cầu:** Lập kết quả cho từng danh tính, quyền giữ, khả năng nhận đủ PX và hướng xử lý tiền. Viết ít nhất ba tiêu chí kiểm chứng không tạo trùng hoặc xâm phạm quyền của khách khác. Không cộng hai ca thành một lịch sử.

<details>
<summary>Tự đối chiếu bài 4</summary>

**Ca X:** Một OX, ba đơn vị quyền nguồn: A/K1 một, A/K2 một và B/K2 một. PX gửi lại phải khôi phục OX; không tạo đơn thứ hai, giữ lần hai, trừ ưu đãi lần hai hoặc khởi tạo khoản thu mới. Tổng vẫn 900.000 theo báo giá đã xác nhận.

**Ca Y:** PX không có phương án nhận đủ vì chỉ còn một A dùng được ở K1; B/K2 đủ không bù được A thiếu. Không lấy quyền A/K2 của PY. Phần giữ A/K1 của PX phải có quyết định giải phóng/phục hồi rõ theo luồng thất bại, không để treo mà vẫn nói khách không có đơn. Khoản thu thật 900.000 không hồi sinh nguồn cho PX; ghi nhận một nghĩa vụ hoàn/đối soát gắn lần mua thất bại. Nếu hoàn đủ thành công theo quyết định thì thu ròng của PX bằng 0; khi còn chờ thì vẫn thể hiện tiền đã thu và nghĩa vụ chưa kết thúc, không báo đã hoàn.

Ba tiêu chí mẫu:

1. Cho trước OX đã chấp nhận trong Ca X, khi nhận lại PX cùng nội dung, thì trả cùng OX và tổng quyền nguồn của OX không tăng.
2. Cho trước PY đã thắng A/K2 trong Ca Y, khi PX kiểm tra lại, thì tổng giữ mới hiệu lực A/K2 vẫn không vượt 1 và PX không được nhận đủ giỏ.
3. Cho trước tiền PX đến muộn sau quyết định thất bại, khi ghi nhận tiền rồi nhận lặp thông báo đó, thì chỉ ghi một khoản thu thật; nghĩa vụ hoàn giữ danh tính riêng và không tự làm phát sinh quyền hàng.

</details>

Một đặc tả đạt mục tiêu của bài phải chứng minh được **đủ nguồn hợp lệ theo phương án**, **giữ đúng một lần theo quyết định** và **giữ nguyên quyền lợi thương mại khi chỉ thay nơi thực hiện**. Tổng tồn toàn mạng chỉ là dữ liệu đầu vào, không phải lời hứa bán hàng.

## Câu hỏi tự kiểm tra

1. Vì sao một nguồn bị loại do không có tuyến giao không có nghĩa tồn của nguồn đó phải giảm?
2. “Tồn đã ròng sau giữ” khác “tồn gộp” thế nào khi tổng hợp nhiều kho?
3. Vì sao quy tắc ưu tiên kho gần nhất không thay thế được kiểm tra tính khả thi của toàn giỏ?
4. Cho chia một dòng giữa hai kho đã đủ để khẳng định đáp ứng giới hạn tối đa hai kiện chưa? Vì sao?
5. Vì sao chuyển phần chưa giao sang nguồn thay thế không được tự chạy lại giá hiện tại của đơn?
6. Khi giữ nguồn thứ hai chưa rõ kết quả, vì sao không tạo một yêu cầu giữ độc lập mới cho chắc?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Bộ lọc tuyến quyết định nguồn có phục vụ **yêu cầu này** hay không, không phải một biến động vật lý hoặc quyền giữ. Hàng vẫn có thể cấp cho khách ở vùng hợp lệ; trừ tồn sẽ tạo thiếu hàng giả cho các khách đó.
2. Số ròng đã loại các phần được hợp đồng nguồn quy định, nên trừ giữ lần nữa sẽ đếm một hạn chế hai lần. Với số gộp, phải biết các phần loại trừ và bảo đảm không chồng lấn trước khi tính khả dụng tại nguồn.
3. Kho gần có thể không đủ một dòng khi cấm chia hoặc không đủ toàn giỏ khi bắt buộc một kho. Cần tìm ít nhất một phương án thỏa điều kiện cứng, sau đó mới chọn phương án tốt hơn theo ưu tiên; thứ tự tham lam không phải bằng chứng không có phương án.
4. Chưa. Một kho có thể tạo nhiều kiện và luồng gom có thể ghép nhiều nguồn. Phải có quy tắc ánh xạ nguồn–nhóm–kiện, dịch vụ và dữ kiện cụ thể; giả định mỗi kho một nhóm chỉ đúng trong ca đã công bố, không được khái quát thành mọi đơn.
5. Giá, phân bổ ưu đãi và phí là cam kết thương mại đã chấp nhận; đổi nơi thực hiện chỉ thay phương án đáp ứng. Nếu nguồn mới buộc đổi ngày hoặc tiền, cần luồng thay đổi có quyền và sự chấp thuận khi áp dụng, không ngầm sửa giao dịch cũ.
6. Kết quả gốc có thể đã giữ thành công dù phản hồi mất. Một tác động độc lập mới có thể chiếm hàng hai lần; phải tra hoặc thử lại theo danh tính tác động gốc, giữ trạng thái chưa rõ và quản lý phần đã giữ trong cùng phương án cho đến khi có căn cứ quyết định.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng SKU, đơn vị bán, chủ hàng, kênh, vùng giao và phiên bản xác nhận mua của kết quả đang xét.
- [ ] Nhận diện các bể nguồn độc lập; kho ảo và kho thật chung hàng không được cộng hai lần.
- [ ] Mỗi nguồn nêu rõ số gộp/ròng, thời điểm và các phần đã trừ; không trừ lại cùng quyền giữ hoặc mức bảo vệ.
- [ ] Loại nguồn không thỏa tuyến, chất lượng, dịch vụ, thời gian hoặc quyền sử dụng mà không làm giảm tồn vật lý sai.
- [ ] Chốt cấp tách toàn đơn/dòng/số lượng, giới hạn nhóm hoặc kiện và cách ánh xạ nguồn sang thực hiện.
- [ ] Kiểm cả giỏ trên nguồn và hạn mức chung; mọi phân bổ đủ lượng nhưng không vượt nguồn, không dùng trùng cấu phần.
- [ ] Tách kết quả có phương án khỏi quyền giữ thực tế và điều kiện tiền ở điểm chấp nhận của mô hình bán.
- [ ] Nghiệm thu hai người mua nguồn cuối và trường hợp chỉ giữ được một phần; người thua không xâm phạm quyền đã cấp.
- [ ] Cùng xác nhận và cùng nội dung khôi phục một đơn; không phát sinh thêm giữ, lượt ưu đãi hoặc khoản thu độc lập.
- [ ] Điều phối lại có quan hệ thay thế, đúng phần chưa thực hiện; không nhân đôi quyền xuất, tự đổi giá hoặc thu thêm phí.
- [ ] Nhận trả khác kho giữ nguồn giao lịch sử; chỉ phần đạt kiểm tra mới tăng khả dụng đúng nơi nhận theo quyết định.
- [ ] Ca O-2107 đối chiếu một khoản thu 750.000, một khoản hoàn 270.000 và thu ròng 480.000; các nhánh độc lập và bản tin lặp không cộng trùng.

## Tài liệu tham khảo

1. [Shopify Help Center — How order routing works](https://help.shopify.com/en/manual/fulfillment/setup/order-routing/understanding-order-routing): Tra quy tắc phân tuyến, giảm tách thực hiện và xếp hạng vị trí; dùng để đặt câu hỏi về điều kiện và ưu tiên, không thay chính sách giả định của bài.
2. [Adobe Commerce — Source algorithms and reservations](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/selection-reservations): Tra quan hệ giữa nguồn, lựa chọn thực hiện và dự trữ; đối chiếu sự khác nhau giữa phương án nguồn với việc kiểm soát lượng có thể bán.
3. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra ý nghĩa hàng thực có, khả dụng, đã cam kết, không được bán và đang về; hỗ trợ xác minh hợp đồng số liệu từng địa điểm trước khi cộng nguồn.
