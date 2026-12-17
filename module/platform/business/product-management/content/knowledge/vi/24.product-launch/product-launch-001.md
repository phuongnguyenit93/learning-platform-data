# Xác định mục tiêu ra mắt, phân khúc và hành vi cần thúc đẩy

> **Trọng tâm bài học:** nối mục tiêu ra mắt, phân khúc ưu tiên và hành vi thể hiện giá trị thành một giả thuyết có thể đo và ra quyết định. **Nguyên tắc cốt lõi:** chốt đơn vị, mẫu số, cửa sổ quan sát và điều kiện bảo vệ trước khi triển khai; không dùng độ tiếp cận hoặc đổi cách tính để thay thế bằng chứng người dùng nhận được giá trị.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt phát hành với ra mắt, hoạt động với đầu ra và kết quả của người dùng.
- Chọn phân khúc ưu tiên bằng vấn đề, hoàn cảnh sử dụng, điều kiện tham gia và khả năng phục vụ.
- Viết hành vi đạt giá trị đầu tiên và hành vi lặp lại phù hợp nhịp công việc, có điều kiện hoàn thành kiểm chứng được.
- Thiết kế chỉ số chính với tử số, mẫu số, mốc bắt đầu, cửa sổ đo, quy tắc khử trùng và điều kiện bảo vệ rõ ràng.
- Tính kết quả ra mắt và đề xuất mở rộng, sửa rồi thử lại hoặc tạm dừng mà không suy diễn quan hệ nhân quả từ số liệu mô tả.

Một đợt ra mắt chỉ có ý nghĩa khi đưa đúng nhóm người dùng đến một giá trị cụ thể của sản phẩm. Công bố tính năng, gửi thông báo hay hoàn thành một sự kiện là những hoạt động có thể cần thiết, nhưng chưa trả lời được ba câu hỏi quyết định: **Ra mắt để thay đổi điều gì? Thay đổi cho ai? Người đó cần làm gì để nhận được giá trị?**

Trong quản lý sản phẩm, ba câu trả lời này nối công việc xác định vấn đề, kiểm chứng giả thuyết và định vị với việc ưu tiên tính năng, lập lộ trình và điều chỉnh sản phẩm bằng số liệu. Nếu chưa thống nhất chúng, đội ngũ rất dễ tối ưu thông điệp cho một nhóm, xây hướng dẫn cho nhóm khác, rồi đánh giá kết quả bằng một chỉ số không liên quan đến cả hai.

Bài học tập trung vào cách xác định mục tiêu của một đợt ra mắt, chọn phân khúc ưu tiên, mô tả hành vi đích và thiết lập bằng chứng để đánh giá. Các tình huống, tên sản phẩm và số liệu minh họa trong bài đều là giả định phục vụ học tập, không phải dữ liệu nghiên cứu hay chuẩn so sánh của thị trường.

## 1. Bắt đầu từ thay đổi mong muốn, không bắt đầu từ danh sách kênh

### Phát hành và ra mắt liên quan nhưng không đồng nhất

**Phát hành** là đưa một phiên bản hoặc khả năng của sản phẩm đến môi trường sử dụng. **Ra mắt** là tổ chức việc đưa một đề xuất giá trị đến một đối tượng xác định, giúp họ tiếp cận, hiểu, thử và sử dụng được giá trị đó. Một lần phát hành có thể mở cho một nhóm nhỏ trước khi truyền thông rộng. Một đợt ra mắt cũng có thể giới thiệu lại khả năng đã có nhưng trước đây chưa phục vụ đúng phân khúc.

Phân biệt này giúp tránh hai suy luận sai:

- “Tính năng đã lên hệ thống, vậy đợt ra mắt đã thành công.” Khả năng truy cập chưa cho biết người dùng có nhận được giá trị hay không.
- “Nhiều người biết đến tính năng, vậy sản phẩm đã được chấp nhận.” Nhận biết chưa chứng minh việc dùng thử, sử dụng lặp lại hoặc sẵn sàng trả tiền.

Một chuỗi lập luận hữu ích là:

```mermaid
flowchart TD
    A["Vấn đề có thật của một phân khúc"] --> B["Giá trị sản phẩm hứa mang lại"]
    B --> C["Hành vi đích và điều kiện hoàn thành"]
    C --> D["Chốt chỉ số, cửa sổ đo và điều kiện bảo vệ"]
    D --> E["Ra mắt giới hạn và quan sát đủ thời gian"]
    E --> F{"Dữ liệu đáng tin và điều kiện bảo vệ đạt?"}
    F -->|Không| G["Khoanh vùng rủi ro hoặc sửa phép đo trước khi kết luận"]
    F -->|Có| H{"Mục tiêu chính đạt?"}
    H -->|Không| I["Tìm trở ngại, sửa giả thuyết và thử lại"]
    H -->|Có| J["Cân nhắc mở rộng theo năng lực phục vụ"]
    I --> C
```

Ví dụ, “đăng bài giới thiệu tính năng nhắc việc trên ba kênh” mô tả công việc của đội ngũ. “Giúp trưởng ca và nhân viên xác nhận được việc bàn giao mà không phải gọi hỏi lại” mô tả một giá trị cần kiểm chứng. Khi giá trị được làm rõ, đội ngũ mới có cơ sở chọn thông điệp, đường dẫn vào sản phẩm và cách hỗ trợ.

### Chọn câu hỏi lớn nhất mà đợt ra mắt cần trả lời

Không phải lần ra mắt nào cũng nên có cùng mục tiêu. Cần xem sản phẩm đang thiếu bằng chứng nào và rủi ro nào đáng giải quyết trước.

| Hoàn cảnh | Câu hỏi ưu tiên | Một dạng kết quả phù hợp |
|---|---|---|
| Giải pháp mới, chưa rõ người dùng có hiểu giá trị | Người gặp vấn đề có hiểu và muốn thử không? | Người đủ điều kiện nhận diện đúng lợi ích và bắt đầu trải nghiệm có ý nghĩa |
| Đã có người quan tâm, khó đi đến giá trị đầu tiên | Bước nào ngăn người dùng hoàn thành công việc? | Tăng tỷ lệ đạt giá trị đầu tiên trong cửa sổ đã định |
| Có dùng thử nhưng ít quay lại | Giá trị có xuất hiện đủ thường xuyên để tạo sử dụng lặp lại? | Tăng số người hoặc tổ chức lặp lại hành vi có giá trị |
| Mở một phân khúc hoặc thị trường mới | Giải pháp có phù hợp trong bối cảnh mới không? | Xác nhận mức sử dụng, nhu cầu hỗ trợ và giới hạn cần xử lý |
| Đã chứng minh được giá trị và có cơ chế thu tiền | Giá trị có chuyển thành kết quả thương mại không? | Chuyển đổi trả phí hoặc doanh thu phù hợp với chi phí và chất lượng |

Bảng này là cách định hướng suy nghĩ, không phải quy tắc cứng. Một lần ra mắt có thể theo dõi nhiều kết quả, nhưng nên nêu rõ kết quả nào quyết định thành công và kết quả nào chỉ giúp chẩn đoán.

## 2. Viết mục tiêu đủ rõ để có thể ra quyết định

### Phân biệt hoạt động, đầu ra và kết quả

Ba tầng dưới đây thường bị trộn vào cùng một bảng mục tiêu:

| Tầng | Ví dụ | Dùng để làm gì? |
|---|---|---|
| Hoạt động | Thiết kế trang giới thiệu, hướng dẫn nhân viên hỗ trợ | Phân công và theo dõi thực hiện |
| Đầu ra hoặc độ tiếp cận | Trang đã xuất bản, số tài khoản được mở quyền, số người thấy thông điệp | Biết công việc đã được phân phối đến đâu |
| Kết quả | Cửa hàng hoàn thành việc bàn giao và tiếp tục dùng ở các ngày sau | Đánh giá giá trị và định hướng sản phẩm |

Một đầu ra có thể là điều kiện bắt buộc, nhưng không nên tự động trở thành bằng chứng cho kết quả. Tương tự, số lượt xem có thể hữu ích khi mục tiêu thực sự là nhận biết trong một tệp cụ thể. Nó trở thành chỉ số gây hiểu lầm khi được dùng để kết luận rằng người dùng đã thay đổi cách làm việc.

### Cấu trúc một phát biểu mục tiêu

Có thể dùng khuôn sau để biến ý định chung thành một thỏa thuận đánh giá:

> Trong **phạm vi và khoảng thời gian xác định**, giúp **đối tượng đủ điều kiện** thực hiện **hành vi thể hiện giá trị**, đạt **mức kết quả đã chọn**, đồng thời giữ **các điều kiện bảo vệ**; dựa trên kết quả để quyết định **bước tiếp theo**.

Không nhất thiết nhồi mọi chi tiết vào một câu dài. Câu mục tiêu có thể ngắn, còn định nghĩa đo lường nằm ngay dưới nó. Điều quan trọng là người thực hiện và người đánh giá không phải tự suy đoán những phần còn thiếu.

Ví dụ còn mơ hồ:

> Ra mắt tốt tính năng bàn giao ca, tăng tương tác và tạo tiếng vang.

Ví dụ rõ hơn:

> Với nhóm 200 cửa hàng đủ điều kiện được mở tính năng trong đợt ra mắt giới hạn, có ít nhất 80 cửa hàng hoàn thành bàn giao được người nhận xác nhận trên ít nhất ba ngày khác nhau trong bảy ngày đầu của từng cửa hàng. Chỉ cân nhắc mở rộng khi kết quả sử dụng và các điều kiện bảo vệ đều đạt.

Phát biểu thứ hai chưa chứng minh tính năng làm giảm thất thoát hoặc tăng lợi nhuận. Nó chỉ xác định một bước bằng chứng cụ thể: các cửa hàng đã dùng tính năng lặp lại theo cách có khả năng tạo giá trị. Nếu muốn khẳng định tác động kinh doanh, cần thêm thiết kế đánh giá và dữ liệu thích hợp.

### Có một mục tiêu chính và các điều kiện bảo vệ

Một cấu trúc gọn thường gồm:

- **Mục tiêu chính:** kết quả quan trọng nhất để đánh giá đợt ra mắt.
- **Chỉ số chẩn đoán:** cho biết điểm tắc nằm ở tiếp cận, hiểu, bắt đầu hay hoàn thành.
- **Điều kiện bảo vệ:** giới hạn không được đánh đổi chỉ để đạt mục tiêu, chẳng hạn sự cố nghiêm trọng, lỗi thao tác hoặc gánh nặng hỗ trợ.
- **Câu hỏi học hỏi:** điều đội ngũ cần hiểu thêm, chẳng hạn vì sao người dùng quay lại hoặc bỏ cuộc.

Không nên có năm “mục tiêu chính” ngang nhau mà không có thứ tự ưu tiên. Nếu đội bán hàng ưu tiên số hợp đồng, đội truyền thông ưu tiên lượt tiếp cận, còn đội sản phẩm ưu tiên sử dụng lặp lại, cần làm rõ quan hệ giữa chúng trước khi triển khai. Nếu không, cùng một kết quả có thể được tuyên bố thành công và thất bại trong cùng cuộc họp.

### Chọn mức mục tiêu từ đâu?

Mức mục tiêu có thể dựa trên dữ liệu thử nghiệm nhỏ, kết quả của luồng gần tương đương, năng lực hỗ trợ, chi phí chấp nhận được và quyết định sắp phải đưa ra. Cần ghi rõ chất lượng của căn cứ.

Đối với khả năng hoàn toàn mới, tỷ lệ sử dụng bằng không trước khi phát hành không phải đường cơ sở hữu ích để chứng minh cải thiện. Có thể cần một đợt thử giới hạn để thiết lập kỳ vọng ban đầu. Nếu mượn số liệu từ một nhóm khác, hãy ghi đó là dữ liệu tham chiếu, không mặc nhiên xem là đối chứng.

Ngưỡng nên được thống nhất trước khi xem kết quả. Khi cần thay đổi vì phát hiện lỗi định nghĩa hoặc dữ liệu, phải giữ lại lý do và phân biệt mục tiêu ban đầu với mục tiêu được sửa. Không hạ ngưỡng sau khi thấy kết quả rồi trình bày như thể ngưỡng đó đã được chọn từ đầu.

## 3. Chọn phân khúc bằng vấn đề và bối cảnh sử dụng

### Một phân khúc hữu ích phải giúp thay đổi quyết định

“Người trẻ thích công nghệ” hoặc “doanh nghiệp nhỏ” thường quá rộng để hướng dẫn một lần ra mắt cụ thể. Những mô tả đó chưa cho biết ai gặp vấn đề, lúc nào vấn đề xảy ra và họ có điều kiện để dùng giải pháp hay không.

Có thể mô tả phân khúc bằng các lớp thông tin sau:

1. **Công việc cần hoàn thành:** người đó đang cố đạt kết quả gì?
2. **Vấn đề và mức độ ảnh hưởng:** điều gì đang gây chậm trễ, sai sót hoặc chi phí?
3. **Tình huống kích hoạt:** sự kiện nào khiến nhu cầu xuất hiện đúng lúc?
4. **Cách xử lý hiện tại:** bảng tính, tin nhắn, gọi điện, phần mềm khác hoặc chấp nhận không xử lý.
5. **Điều kiện sử dụng:** thiết bị, quyền truy cập, dữ liệu đầu vào, người cộng tác và khả năng thay đổi quy trình.
6. **Khả năng tiếp cận:** đội ngũ có thể tìm, mời và hỗ trợ họ bằng cách phù hợp hay không?

Thông tin nhân khẩu học, quy mô doanh nghiệp hoặc ngành nghề vẫn có ích khi chúng giải thích sự khác biệt về nhu cầu và cách tiếp cận. Không nên dùng chúng thay cho việc hiểu vấn đề.

Ví dụ có thể hành động được:

> Cửa hàng đồ uống độc lập có 5–15 nhân viên và ít nhất hai ca mỗi ngày; trưởng ca thường bàn giao việc còn dang dở bằng nhóm chat; cả người giao và người nhận có tài khoản trong sản phẩm; cửa hàng chưa cần điều phối tập trung nhiều chi nhánh.

Từ mô tả này, đội ngũ có thể thiết kế tình huống minh họa, chọn người cần hướng dẫn, xác định thời điểm gợi ý và nhận ra yêu cầu nào nằm ngoài đợt ra mắt.

### Tách người sử dụng, người quyết định và người trả tiền

Trong sản phẩm cho tổ chức, một “khách hàng” có thể bao gồm nhiều vai trò. Đếm tất cả các vai trò thành những khách hàng độc lập sẽ làm sai cả mục tiêu và cách đo.

| Vai trò | Quan tâm chính trong ví dụ bàn giao ca | Hệ quả với hành vi đích |
|---|---|---|
| Chủ cửa hàng, có thể là người mua | Công việc không bị bỏ sót; thay đổi quy trình có đáng công hay không | Chấp thuận thử quy trình và bố trí người phụ trách |
| Trưởng ca, người khởi xướng sử dụng | Viết bàn giao nhanh, biết đã có người nhận | Tạo bàn giao có nội dung công việc và chỉ định đúng người nhận |
| Nhân viên nhận ca | Biết việc nào cần tiếp tục, thao tác không gây phiền | Đọc và xác nhận đã nhận bàn giao |
| Người hỗ trợ triển khai | Thiết lập tài khoản, giải thích quyền và cách dùng | Giúp nhóm vượt trở ngại ban đầu mà không làm thay toàn bộ |

Một cá nhân có thể giữ nhiều vai trò. Cũng không nên cho rằng người mở email giới thiệu là người có quyền thay đổi quy trình hoặc là người trực tiếp thực hiện hành vi trong ứng dụng.

Với hành vi mang tính phối hợp, chỉ hướng dẫn người tạo mà bỏ quên người nhận có thể làm hỏng toàn bộ đường đến giá trị. Khi đó, vấn đề không nhất thiết nằm ở thông điệp thu hút người dùng mới.

### So sánh các phân khúc trước khi chọn

Một bảng so sánh định tính thường đủ để bộc lộ đánh đổi:

| Tiêu chí | Cửa hàng độc lập có nhiều ca | Chuỗi nhiều chi nhánh | Nhóm văn phòng bàn giao thưa |
|---|---|---|---|
| Tần suất xuất hiện nhu cầu | Hằng ngày | Hằng ngày, nhiều cấp phối hợp | Có thể chỉ vài lần mỗi tháng |
| Phù hợp với tính năng hiện tại | Có thể thử trong một cửa hàng | Có thể thiếu quản trị tập trung và báo cáo | Có thể thừa quy trình so với nhu cầu |
| Đường đến giá trị | Trưởng ca và người nhận cùng tham gia | Cần thêm người phê duyệt, thiết lập và đào tạo | Phải chờ đúng dịp phát sinh công việc |
| Khả năng hỗ trợ trong đợt nhỏ | Có thể hỗ trợ theo nhóm cửa hàng | Dễ vượt năng lực hỗ trợ hiện tại | Khó thu đủ quan sát trong một tuần |
| Câu hỏi còn thiếu | Xác nhận có thực sự hữu ích không? | Có đáp ứng đủ yêu cầu tổ chức không? | Nhu cầu có đủ thường xuyên không? |

Đây là các giả thuyết của tình huống minh họa, cần được kiểm chứng chứ không phải đặc điểm đúng với mọi cửa hàng hay văn phòng. Có thể chấm điểm nếu cần so sánh nhiều lựa chọn, nhưng điểm số không làm bằng chứng yếu trở nên đáng tin. Nên ghi kèm điều chưa biết và dữ liệu nào có thể thay đổi lựa chọn.

### Ghi rõ được chọn, chưa được chọn và vì sao

Kết quả chọn phân khúc nên có ba phần:

- **Phân khúc ưu tiên:** được tối ưu thông điệp, hướng dẫn và hỗ trợ trong đợt này.
- **Nhóm theo dõi riêng:** có thể tham gia nếu sản phẩm cho phép, nhưng kết quả không được trộn tùy tiện với nhóm ưu tiên.
- **Ngoài phạm vi:** chưa phục vụ trong đợt này vì thiếu khả năng hoặc chưa đủ bằng chứng, không phải kết luận rằng họ không có nhu cầu.

Chẳng hạn, chưa chọn chuỗi nhiều chi nhánh vì chưa có quản trị tập trung là một giới hạn sản phẩm có thể thay đổi về sau. Nó không phải lý do để tuyên bố phân khúc này không hấp dẫn.

Tiêu chí chọn phải kiểm tra được trước khi nhận kết quả. Nếu chỉ giữ lại những khách hàng đã dùng thành công để gọi là “đúng phân khúc”, đội ngũ sẽ tự tạo ra một tỷ lệ thành công đẹp nhưng không hữu ích cho quyết định mở rộng.

## 4. Mô tả hành vi đích theo giá trị thực

### Đi xa hơn các động từ “xem”, “bấm” và “tương tác”

Một hành vi đích rõ thường có dạng:

> **Ai** thực hiện **việc gì**, với **đối tượng nào**, trong **bối cảnh nào**, đạt **điều kiện hoàn thành nào**, trong **cửa sổ thời gian nào**?

So sánh:

| Mô tả còn yếu | Mô tả rõ hơn |
|---|---|
| Người dùng tương tác với tính năng mới | Trưởng ca tạo một bàn giao cho cửa hàng và một thành viên khác xác nhận đã nhận |
| Tăng số lần nhấn nút xác nhận | Tăng số cửa hàng có bàn giao được người nhận xác nhận đúng luồng |
| Người dùng quay lại nhiều hơn | Cửa hàng hoàn thành bàn giao có xác nhận trên ít nhất ba ngày khác nhau trong bảy ngày đầu |

Một lần nhấn nút vẫn có thể cần được ghi nhận để tìm lỗi giao diện, nhưng bản thân nó chưa phản ánh đầy đủ giá trị. Nếu chỉ tối ưu số lần nhấn, đội ngũ có thể vô tình khuyến khích thao tác lặp, xác nhận nhầm hoặc thông báo quá mức.

Ngay cả “đã xác nhận” cũng chỉ là dấu hiệu quan sát được của việc tiếp nhận, không chứng minh rằng người nhận đã hiểu hết hoặc hoàn thành mọi công việc. Cần giữ ranh giới này khi diễn giải kết quả.

### Tách hành vi chuẩn bị, giá trị đầu tiên và lặp lại

Một hành trình sử dụng có thể gồm:

```text
Được mở quyền và biết có tính năng
    → Hiểu dùng trong tình huống nào
    → Thiết lập đủ điều kiện phối hợp
    → Tạo bàn giao
    → Một người khác nhận và xác nhận
    → Nhóm tiếp tục dùng khi có lần chuyển ca sau
```

Các bước có vai trò khác nhau:

- **Chuẩn bị:** tạo tài khoản, mời đồng nghiệp, chọn cửa hàng. Những bước này giúp hành vi có thể xảy ra nhưng chưa phải giá trị cuối.
- **Giá trị đầu tiên:** có một bàn giao thực tế được người nhận xác nhận theo định nghĩa đã thống nhất.
- **Giá trị lặp lại:** hành vi có giá trị tiếp tục xuất hiện ở những lần cần dùng sau.

Tần suất mong muốn phải phù hợp nhịp của công việc. Yêu cầu dùng ba ngày trong một tuần có thể hợp lý để thử một quy trình bàn giao hằng ngày, nhưng không phù hợp với sản phẩm làm báo cáo cuối tháng. Một thước đo lặp lại đặt sai chu kỳ sẽ đánh giá nhầm người dùng đang sử dụng đúng nhu cầu.

### Tìm trở ngại trước khi chọn biện pháp thúc đẩy

Khi hành vi chưa xảy ra, cần phân biệt các loại trở ngại thay vì mặc định gửi thêm thông báo:

| Trở ngại | Dấu hiệu cần tìm | Một hướng xử lý có thể thử |
|---|---|---|
| Chưa thấy lợi ích | Người dùng không giải thích được tính năng giúp việc gì | Minh họa một tình huống bàn giao quen thuộc và kết quả nhận được |
| Không biết bắt đầu | Có mở màn hình nhưng không tạo được bàn giao | Hướng dẫn ngắn tại chỗ, ví dụ cấu trúc nội dung, đường vào dễ thấy |
| Thiếu điều kiện phối hợp | Người tạo đã xong nhưng người nhận chưa có quyền | Kiểm tra tài khoản, vai trò và lời mời trước khi yêu cầu xác nhận |
| Chi phí thao tác cao | Phải nhập lại nhiều dữ liệu hoặc đi qua nhiều màn hình | Rút gọn các bước không cần thiết, cho tái sử dụng phần thông tin phù hợp |
| Không tin vào trạng thái | Vẫn phải gọi điện hỏi đã nhận chưa | Làm rõ ai đã nhận, lúc nào và điều gì được xác nhận |
| Không có nhu cầu ở thời điểm đó | Người dùng hiểu nhưng chưa có ca cần bàn giao | Gợi ý theo tình huống phát sinh thay vì nhắc lặp tùy tiện |

Các biện pháp trên là giả thuyết thiết kế. Cần quan sát hoặc hỏi người dùng để biết trở ngại nào thực sự tồn tại. Một tỷ lệ rơi ở một bước giúp đặt câu hỏi, không tự chứng minh nguyên nhân.

### Không thúc đẩy hành vi làm đẹp số liệu nhưng giảm giá trị

Không tự động xác nhận thay người nhận, đặt sẵn lựa chọn gây hiểu nhầm, chặn việc quan trọng để ép trải nghiệm tính năng mới hoặc gửi thông báo dồn dập chỉ nhằm tăng số lần mở. Nếu cần xin quyền hoặc mời người khác, phải giải thích mục đích và để người dùng lựa chọn phù hợp.

Hành vi đích tốt phải có ý nghĩa đối với công việc của người dùng. Khi mục tiêu của đội ngũ và lợi ích người dùng lệch nhau, cần sửa mục tiêu hoặc cách triển khai, không dùng thiết kế gây áp lực để che sự lệch đó.

## 5. Nối mục tiêu, phân khúc và hành vi thành một giả thuyết đo được

### Viết chuỗi giả thuyết có thể bị bác bỏ

Một cấu trúc thực dụng là:

> Với **phân khúc S**, nếu cung cấp **giá trị V** và giúp vượt **trở ngại B**, thì **hành vi H** sẽ xuất hiện ở **mức T** trong **thời gian W**, trong khi **điều kiện bảo vệ G** được giữ. Nếu không đạt, cần phân biệt lỗi tiếp cận, lỗi trải nghiệm và giả thuyết giá trị chưa đúng.

Ví dụ:

> Với các cửa hàng độc lập có nhiều ca, nếu việc tạo bàn giao ngắn gọn và người nhận thấy rõ cần xác nhận điều gì, một tỷ lệ đủ lớn cửa hàng sẽ dùng quy trình này lặp lại trong tuần đầu. Nếu họ chỉ tạo một lần rồi quay về nhóm chat, cần tìm hiểu liệu giá trị xác nhận có đủ lớn so với chi phí thay đổi thói quen hay không.

Cách viết này buộc đội ngũ nêu quan hệ giữa vấn đề và hành vi. Nó cũng cho phép nhận kết quả không ủng hộ giả thuyết mà không biến mọi thất bại thành lỗi của kênh truyền thông.

### Định nghĩa đơn vị và mẫu số trước khi đo

Mỗi chỉ số cần ít nhất những thông tin sau:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Đơn vị phân tích | Đếm người, tài khoản, cửa hàng, tổ chức hay giao dịch? |
| Tập đủ điều kiện | Ai đáp ứng điều kiện tham gia và được xác định lúc nào? |
| Tử số | Sự kiện hoặc điều kiện thành công chính xác là gì? |
| Mẫu số | Toàn bộ nhóm được mở quyền, nhóm đã thấy thông điệp hay nhóm đã bắt đầu? |
| Mốc bắt đầu | Từ lúc mở quyền, đăng ký hay lần sử dụng đầu? |
| Cửa sổ đo | Đếm trong bao lâu, xử lý nhóm chưa đủ thời gian ra sao? |
| Loại trừ và khử trùng | Tài khoản thử, thao tác lặp, người cùng tổ chức được xử lý thế nào? |
| Dữ liệu và người phụ trách | Dữ liệu đến từ đâu, ai xác nhận đã đủ tin cậy để ra quyết định? |

Không có mẫu số duy nhất đúng cho mọi câu hỏi. Tỷ lệ thành công trên toàn bộ nhóm được mở quyền phản ánh cả khả năng đưa người dùng đến trải nghiệm. Tỷ lệ thành công trong nhóm đã bắt đầu giúp hiểu khả năng hoàn thành. Cần đặt tên riêng cho hai tỷ lệ, không thay cái này bằng cái kia khi báo cáo.

Với hành vi phối hợp của nhiều nhân viên, thường cần đánh giá ở cấp cửa hàng hoặc tổ chức. Một cửa hàng có 15 nhân viên không nên tự động tạo ra trọng lượng gấp ba cửa hàng có 5 nhân viên nếu mục tiêu đang là tỷ lệ cửa hàng chấp nhận quy trình.

### Đừng quên thời gian quan sát

Nếu cửa hàng A được mở quyền hôm thứ Hai và cửa hàng B được mở quyền hôm thứ Sáu, báo cáo vào Chủ nhật chưa cho B cùng cơ hội bảy ngày như A. Có thể:

- Báo cáo riêng những nhóm đã đủ cửa sổ bảy ngày, đồng thời nêu số nhóm đang chờ đủ thời gian.
- Hoặc tổ chức một nhóm ra mắt cùng mốc bắt đầu để đơn giản hóa việc đọc kết quả.

Không loại cửa hàng ra khỏi mẫu số chỉ vì họ chưa mở ứng dụng, nếu mục tiêu ban đầu là kết quả trên toàn bộ nhóm đã được mở quyền. Nếu thay đổi phạm vi tiếp cận là một phần của vấn đề, việc loại họ sẽ che mất vấn đề đó.

### Chọn dữ liệu đủ dùng, không thu thập quá mức

Để đo hành trình bàn giao, đội ngũ có thể cần mã cửa hàng, mã bàn giao, vai trò người thao tác, thời điểm và kết quả của sự kiện. Không nhất thiết đưa nội dung chi tiết của bàn giao hoặc thông tin cá nhân không liên quan vào hệ thống phân tích.

Cần có cách phân biệt sự kiện nghiệp vụ thành công với việc chỉ nhấn nút. Ví dụ, xác nhận thành công nên gắn với trạng thái đã được hệ thống lưu, thay vì chỉ dựa vào thao tác ở màn hình. Đồng thời phải quy định khử trùng sự kiện gửi lại để một bàn giao không được tính nhiều lần.

## 6. Sản phẩm mẫu: ra mắt giới hạn tính năng bàn giao ca

### Bối cảnh và lựa chọn phạm vi

Giả sử sản phẩm **Bàn Giao** đang giúp cửa hàng quản lý công việc trong ngày. Đội ngũ bổ sung tính năng tạo bàn giao giữa hai ca và ghi nhận người nhận đã xác nhận. Lần ra mắt này ưu tiên kiểm chứng việc dùng lặp lại, chưa đặt mục tiêu doanh thu vì tính năng nằm trong gói hiện tại và chưa có thử nghiệm giá riêng.

Phân khúc được chọn là các cửa hàng đồ uống độc lập có 5–15 nhân viên, ít nhất hai ca mỗi ngày, đã có người phụ trách vận hành trong sản phẩm và có ít nhất hai thành viên đủ quyền sử dụng luồng bàn giao. Trong ví dụ, 200 cửa hàng đáp ứng điều kiện được chọn trước khi mở tính năng. Năng lực hỗ trợ của đợt này được giới hạn ở 200 cửa hàng.

Chưa bao gồm chuỗi cần báo cáo đa chi nhánh, tài khoản nội bộ và tài khoản thử nghiệm. Lý do loại từng nhóm được ghi trước. Những cửa hàng không dùng sau khi được mở quyền vẫn ở trong mẫu số đánh giá.

**Giá trị được định vị:** trưởng ca và người nhận biết rõ việc nào đã được bàn giao, thay vì phải tìm lại tin nhắn và hỏi xem ai đã nhận. Đây là lời hứa cần kiểm chứng bằng trải nghiệm thực tế, không phải kết quả đã được chứng minh.

### Định nghĩa mục tiêu chính

Đợt ra mắt giới hạn đặt mục tiêu ít nhất **40% trong 200 cửa hàng**, tương đương **80 cửa hàng**, đạt hành vi sử dụng lặp lại trong bảy ngày đầu kể từ lúc được mở tính năng.

Trong tình huống này:

- **Mốc bắt đầu `t0`:** thời điểm hệ thống mở quyền tính năng cho cửa hàng. Cả 200 cửa hàng được mở quyền cùng một đợt.
- **Cửa sổ đo:** từ `t0` đến trước `t0 + 7 × 24 giờ`.
- **Bàn giao hợp lệ:** bàn giao thuộc cửa hàng, được tạo và được một thành viên khác của cùng cửa hàng xác nhận thành công trong cửa sổ đo; thời gian từ tạo đến xác nhận không quá 24 giờ; không phải dữ liệu thử đã được đánh dấu.
- **Giá trị đầu tiên:** cửa hàng có ít nhất một bàn giao hợp lệ.
- **Sử dụng lặp lại:** cửa hàng có bàn giao hợp lệ được xác nhận trên ít nhất ba ngày lịch khác nhau theo múi giờ cửa hàng đã ghi nhận tại `t0`.
- **Khử trùng:** mỗi mã bàn giao chỉ được tính một lần, mỗi cửa hàng chỉ đóng góp một lần vào tử số của tỷ lệ sử dụng lặp lại.

Quy tắc cả lúc tạo lẫn lúc xác nhận đều nằm trong cửa sổ giúp chốt số sau đúng bảy ngày. Vì vậy, bàn giao tạo sát cuối cửa sổ nhưng xác nhận sau khi cửa sổ đã kết thúc sẽ không được tính vào kết quả tuần đầu. Nếu muốn cách tính khác, phải định nghĩa thêm thời gian chờ dữ liệu trước khi triển khai.

Các ngưỡng ba ngày, bảy ngày và 24 giờ là lựa chọn minh họa cho công việc chuyển ca trong ví dụ. Chúng không phải chuẩn áp dụng cho mọi sản phẩm.

### Điều kiện bảo vệ và căn cứ đặt mục tiêu

Đội ngũ giả định thống nhất các điều kiện sau trước khi ra mắt:

| Điều kiện bảo vệ | Cách đọc trong đợt minh họa |
|---|---|
| Sự cố nghiêm trọng về truy cập sai dữ liệu giữa các cửa hàng | Phát hiện một sự cố đã được xác minh thì tạm dừng mở rộng, khoanh vùng và xử lý |
| Tỷ lệ thao tác xác nhận kết thúc bằng lỗi kỹ thuật | Không vượt 2% tổng số lần thử xác nhận có kết quả trong cửa sổ đo |
| Cửa hàng cần hỗ trợ trực tiếp vì không hoàn thành được thao tác tạo hoặc xác nhận | Không quá 10% trong 200 cửa hàng; một cửa hàng liên hệ nhiều lần vẫn chỉ tính một cửa hàng |

Một lần thử xác nhận trong chỉ số lỗi là một yêu cầu do người dùng chủ động thực hiện và có kết quả cuối cùng thành công hoặc lỗi. Việc hệ thống tự gửi lại cùng yêu cầu không tạo lần thử mới; người dùng tự thử lại sau lỗi được ghi nhận riêng. Định nghĩa này cần nhất quán giữa báo cáo lỗi và tổng số lần thử.

Giả sử một đợt thử trước có 28 trên 100 cửa hàng đạt định nghĩa dùng lặp lại tương tự, tức 28%. Đội ngũ chọn 40% cho đợt này dựa trên việc đã giảm bớt bước thiết lập và muốn có bằng chứng đủ tốt trước khi đầu tư mở rộng. Đây là kỳ vọng để kiểm chứng, không phải lời bảo đảm rằng cải tiến sẽ tạo mức tăng đó. Chênh lệch mục tiêu so với mốc tham chiếu là **12 điểm phần trăm**.

Hai nhóm cửa hàng có thể khác nhau về nhu cầu hoặc mức hỗ trợ, nên so sánh với đợt trước chỉ mang tính mô tả. Muốn kết luận mức tăng do một thay đổi cụ thể gây ra, cần một thiết kế so sánh phù hợp và xem xét độ bất định, không chỉ lấy hai tỷ lệ trừ nhau.

### Chỉ số hành trình và trách nhiệm

| Điểm quan sát | Dữ liệu tối thiểu cần có | Câu hỏi giúp trả lời |
|---|---|---|
| Cửa hàng được mở tính năng | Mã cửa hàng, thời điểm mở quyền, nhóm ra mắt | Mẫu số đã được cố định đúng chưa? |
| Có thành viên thấy phần giới thiệu | Mã cửa hàng, sự kiện hiển thị đủ điều kiện | Thông điệp đã chạm đến nhóm nào? |
| Có bàn giao đầu tiên được tạo | Mã cửa hàng, mã bàn giao, thời điểm tạo | Người dùng có bắt đầu quy trình không? |
| Có người khác xác nhận | Mã bàn giao, mã người tạo và người nhận dạng định danh nội bộ, thời điểm thành công | Nhóm có đi đến giá trị phối hợp không? |
| Dùng trên nhiều ngày | Ngày xác nhận theo múi giờ đã quy định | Hành vi có lặp theo nhịp chuyển ca không? |
| Lỗi hoặc cần hỗ trợ | Kết quả thao tác, loại lỗi hoặc loại yêu cầu hỗ trợ | Chi phí sử dụng và mức rủi ro có chấp nhận được không? |

Đội sản phẩm chịu trách nhiệm về định nghĩa giá trị và quyết định; người phụ trách dữ liệu và kỹ thuật xác nhận sự kiện phản ánh đúng trạng thái nghiệp vụ; bộ phận tiếp xúc khách hàng ghi nhận trở ngại mà không sửa nghĩa chỉ số. Phân công cụ thể có thể khác giữa các tổ chức, nhưng không nên để một chỉ số quan trọng không có người chịu trách nhiệm.

### Đọc một kết quả giả định

Sau khi cả 200 cửa hàng đều đủ bảy ngày quan sát, giả sử có kết quả:

| Mốc tích lũy trong cùng nhóm | Số cửa hàng | Tỷ lệ trên toàn bộ 200 cửa hàng |
|---|---:|---:|
| Được mở quyền | 200 | 100% |
| Có thành viên thấy giới thiệu | 170 | 85% |
| Có tạo bàn giao sau khi thấy giới thiệu | 120 | 60% |
| Có ít nhất một bàn giao hợp lệ | 90 | 45% |
| Có bàn giao hợp lệ trên ít nhất ba ngày | 76 | 38% |

Trong bảng này, các mốc sau được giả định nằm trong mốc trước và theo đúng trình tự. Nếu sản phẩm có đường sử dụng bỏ qua phần giới thiệu, cần báo cáo đường đó riêng hoặc thay định nghĩa bảng, không tự ép mọi người dùng vào một phễu không có thật.

Kết quả chính là:

```text
Tỷ lệ sử dụng lặp lại = 76 / 200 = 38%
Mục tiêu = 80 / 200 = 40%
Khoảng thiếu so với mục tiêu = 4 cửa hàng = 2 điểm phần trăm
```

Không được dùng `76 / 90 ≈ 84,4%` để tuyên bố đạt mục tiêu 40%. Tỷ lệ 84,4% trả lời một câu hỏi khác: trong số cửa hàng đã đạt giá trị đầu tiên, bao nhiêu cửa hàng tiếp tục đạt điều kiện lặp lại.

Một số chỉ số chẩn đoán khác:

- `120 / 170 ≈ 70,6%`: tỷ lệ tạo bàn giao trong số cửa hàng đã thấy giới thiệu.
- `90 / 120 = 75%`: tỷ lệ đạt giá trị đầu tiên trong số đã tạo bàn giao.
- `76 / 90 ≈ 84,4%`: tỷ lệ đạt điều kiện lặp lại trong số đã có giá trị đầu tiên.

Giả sử có 6 lần lỗi trong 400 lần thử xác nhận có kết quả, tỷ lệ lỗi là `6 / 400 = 1,5%`, đạt giới hạn minh họa 2%. Có 18 cửa hàng cần hỗ trợ trực tiếp vì thao tác, tương đương `18 / 200 = 9%`, đạt giới hạn 10%. Không có sự cố truy cập sai dữ liệu nghiêm trọng được phát hiện và xác minh trong đợt này. Phát biểu cuối không chứng minh hệ thống không còn rủi ro; nó chỉ mô tả điều quan sát được trong phạm vi theo dõi.

**Kết luận phù hợp:** các điều kiện bảo vệ quan sát được đạt, nhưng mục tiêu chính chưa đạt. Chưa đủ cơ sở mở rộng theo quy tắc đã thống nhất. Cần tìm hiểu nhóm không thấy giới thiệu, nhóm đã thấy nhưng chưa tạo và nhóm tạo nhưng chưa phối hợp thành công trước khi chọn thay đổi tiếp theo.

Không thể chỉ từ bảng này kết luận “nút tạo khó dùng” hoặc “người dùng không cần xác nhận”. Có thể lấy mẫu người dùng ở từng điểm dừng, kết hợp quan sát luồng, kiểm tra lỗi và trao đổi về công việc thực tế để phân biệt các giả thuyết đó.

### Đọc cả chất lượng của mức sử dụng

Ngay cả khi đạt 80 cửa hàng, vẫn cần biết họ có thực sự dùng vào việc bàn giao hay chỉ làm thử theo hướng dẫn. Nếu nhân viên hỗ trợ tạo thay phần lớn nội dung, kết quả có thể cho thấy mô hình triển khai có hỗ trợ hiệu quả, chưa chứng minh trải nghiệm tự phục vụ đã tốt.

Cần ghi nhận mức hỗ trợ như một phần bối cảnh, hỏi người dùng về giá trị đã nhận và tách bàn giao thử theo quy tắc đặt trước. Không tự loại những trường hợp bất tiện khỏi số liệu sau khi đã xem kết quả. Nếu phát hiện lỗi đo hoặc dữ liệu thử chưa được đánh dấu, phải công bố cách sửa và tác động lên kết luận.

### Sản phẩm đầu ra: brief ra mắt và bảng quyết định đã điền

Bản brief dưới đây tổng hợp dữ kiện của chính tình huống Bàn Giao để các bên có thể dùng chung, không phải một ví dụ mới. Các quy tắc được chốt trước khi mở quyền; phần kết quả chỉ được bổ sung khi kết thúc quan sát.

| Trường trong brief | Nội dung đã thống nhất |
|---|---|
| Phạm vi và câu hỏi | Tính năng bàn giao ca trong gói hiện tại; kiểm chứng cửa hàng có dùng quy trình phối hợp lặp lại không, chưa đánh giá chuyển đổi trả phí |
| Nhóm ưu tiên | 200 cửa hàng đồ uống độc lập, 5–15 nhân viên, ít nhất hai ca/ngày và hai thành viên đủ quyền; cố định danh sách tại `t0` |
| Ngoài phạm vi | Chuỗi cần quản trị đa chi nhánh, tài khoản nội bộ và thử nghiệm; không loại thêm cửa hàng chỉ vì không sử dụng |
| Giá trị và vai trò | Chủ cửa hàng chấp thuận thử; trưởng ca tạo bàn giao; thành viên khác cùng cửa hàng nhận và xác nhận để biết việc cần tiếp tục |
| Hành vi đầu tiên | Một bàn giao thực tế hợp lệ được người nhận khác người tạo xác nhận; chỉ tính khi trạng thái thành công đã lưu |
| Hành vi lặp lại | Có bàn giao hợp lệ được xác nhận trên ít nhất ba ngày lịch khác nhau theo múi giờ cửa hàng tại `t0` |
| Mục tiêu và cửa sổ | Ít nhất 80/200 cửa hàng, tức 40%, trong `[t0, t0 + 7 × 24 giờ)`; cả tạo và xác nhận thuộc cửa sổ, cách nhau không quá 24 giờ |
| Nguồn và chủ trì | Nhật ký mở quyền, trạng thái nghiệp vụ bàn giao, kết quả lần thử xác nhận và danh sách hỗ trợ; dữ liệu/kỹ thuật kiểm tra phép đo, PM chủ trì đánh giá, vận hành xác nhận năng lực trước mở rộng |
| Bảo vệ | Không có sự cố truy cập sai dữ liệu nghiêm trọng đã xác minh; lỗi xác nhận ≤2%; cửa hàng cần hỗ trợ trực tiếp vì thao tác ≤10% |
| Kết quả cuối cửa sổ | 76/200 = 38%; lỗi 6/400 = 1,5%; hỗ trợ 18/200 = 9%; chưa phát hiện sự cố truy cập sai dữ liệu nghiêm trọng đã xác minh |
| Quyết định và bước tiếp theo | Chưa mở rộng vì thiếu bốn cửa hàng so với mục tiêu; PM cùng dữ liệu/kỹ thuật rà phép đo, quan sát các điểm dừng và xác định trở ngại trước khi chốt thay đổi cho đợt thử kế tiếp |

**Bảng quyết định theo thứ tự ưu tiên:** đọc từ trên xuống; chưa đủ dữ liệu không đồng nghĩa với thất bại sử dụng, còn đạt tỷ lệ sử dụng không được lấn át rủi ro.

| Điều kiện quan sát | Quyết định | Hành động cụ thể |
|---|---|---|
| Có sự cố truy cập sai dữ liệu nghiêm trọng đã xác minh | Ưu tiên xử lý rủi ro, chưa mở rộng dù tỷ lệ sử dụng cao | Kỹ thuật/vận hành khoanh vùng, bảo vệ bên bị ảnh hưởng và xác minh khắc phục trước khi đánh giá tiếp |
| Chưa đủ cửa sổ hoặc dữ liệu trùng/mất chưa xác định tác động | Chưa chốt kết quả | Dữ liệu/kỹ thuật đối soát trạng thái nghiệp vụ, nêu phần chưa đủ quan sát và thời điểm đọc lại |
| Đủ dữ liệu, nhưng lỗi >2% hoặc hỗ trợ >10% | Chưa mở rộng | Sửa nguyên nhân lỗi hoặc mô hình hỗ trợ rồi đánh giá lại trong đợt được định nghĩa trước |
| Đủ dữ liệu, bảo vệ đạt, sử dụng lặp lại <40% | Chưa mở rộng; đây là nhánh của kết quả 38% | Tìm trở ngại theo hành trình, chọn giả thuyết thay đổi; giữ nguyên kết luận đợt hiện tại |
| Đủ dữ liệu, bảo vệ đạt, sử dụng lặp lại ≥40% | Được cân nhắc, chưa tự động mở rộng | PM và vận hành xác nhận chất lượng sử dụng, năng lực phục vụ và phạm vi đợt tiếp theo |

Các tiêu chí nghiệm thu hành vi giúp kiểm tra brief bằng dữ kiện cụ thể:

- **Trường hợp đạt:** Given cửa hàng trong danh sách tại `t0`, When ba bàn giao thực được thành viên khác cùng cửa hàng xác nhận ở ba ngày lịch khác nhau, mọi thời điểm nằm trong cửa sổ và từng độ trễ không quá 24 giờ, Then cửa hàng đóng góp đúng một đơn vị vào tử số.
- **Ngoại lệ gửi lại:** Given một bàn giao đã được tính, When cùng mã bàn giao xuất hiện thêm do sự kiện gửi lại, Then không thêm lượt thành công hoặc ngày sử dụng mới; khử trùng theo mã bàn giao và trạng thái nghiệp vụ.
- **Biên cuối cửa sổ:** Given bàn giao được tạo trước khi hết bảy ngày, When xác nhận xảy ra đúng `t0 + 7 × 24 giờ`, Then không tính vào tuần đầu vì đầu phải của cửa sổ không bao gồm; cửa hàng vẫn ở mẫu số 200.
- **Ngoại lệ vai trò:** Given người tạo và người xác nhận là cùng một thành viên, When hệ thống nhận thao tác xác nhận, Then trường hợp đó không phải bàn giao hợp lệ theo mục tiêu phối hợp, dù màn hình có ghi nhận thao tác.

**Vì sao thiết kế như vậy?**

1. **Chọn cửa hàng làm đơn vị** vì giá trị cần cả người giao lẫn người nhận; đếm nhân viên sẽ cho cửa hàng đông người trọng số lớn hơn mà không phản ánh đúng mức chấp nhận quy trình.
2. **Giữ mẫu số tại lúc mở quyền** để thất bại tiếp cận không biến mất khỏi đánh giá. Các tỷ lệ có điều kiện vẫn giúp tìm điểm tắc nhưng không thay mục tiêu 80/200.
3. **Yêu cầu ba ngày khác nhau và trạng thái đã lưu** để phân biệt thử nhiều lần trong một buổi với lặp lại công việc; lựa chọn này vẫn chỉ là tín hiệu sử dụng, chưa chứng minh giảm thất thoát.
4. **Tách điều kiện bảo vệ khỏi chỉ số chính** để không đánh đổi an toàn dữ liệu hoặc quá tải hỗ trợ lấy một con số sử dụng đẹp. Đạt mục tiêu là điều kiện cần để cân nhắc mở rộng trong ca này, không phải mệnh lệnh mở rộng.

## 7. Biến lựa chọn thành một bản tóm tắt dùng chung

Trước khi làm kế hoạch kênh chi tiết, người quản lý sản phẩm có thể chuẩn bị bản tóm tắt ngắn dưới đây. Đây là thỏa thuận về ý định và cách đánh giá, không thay thế lịch triển khai, quy trình vận hành hay phương án xử lý sự cố.

```text
Tên và phạm vi đợt ra mắt:
- Khả năng nào được giới thiệu? Nhóm nào được mở quyền?
- Đang kiểm chứng điều gì và quyết định nào sẽ được đưa ra?

Vấn đề và giá trị:
- Công việc nào của người dùng đang khó?
- Họ đang xử lý bằng cách nào?
- Sản phẩm hứa giúp thay đổi điều gì, với bằng chứng hiện có nào?

Phân khúc ưu tiên:
- Tiêu chí nhận diện và điều kiện tham gia:
- Người sử dụng, người quyết định, người trả tiền:
- Nhóm chưa phục vụ trong đợt này và lý do:
- Các giả định còn thiếu bằng chứng:

Hành vi:
- Hành vi chuẩn bị:
- Hành vi đạt giá trị đầu tiên:
- Hành vi lặp lại phù hợp nhịp nhu cầu:
- Trở ngại chính cần kiểm chứng:

Đánh giá:
- Mục tiêu chính, đơn vị, tử số, mẫu số:
- Mốc bắt đầu và cửa sổ thời gian:
- Mức mục tiêu và căn cứ:
- Chỉ số chẩn đoán và điều kiện bảo vệ:
- Nguồn dữ liệu, người phụ trách và giới hạn diễn giải:

Quy tắc quyết định:
- Khi nào được cân nhắc mở rộng?
- Khi nào cần sửa rồi thử lại?
- Khi nào phải dừng vì rủi ro?
- Ngày đọc kết quả khi các nhóm đã đủ thời gian quan sát:
```

Một quy tắc quyết định có thể là: chỉ cân nhắc mở rộng khi mục tiêu chính và điều kiện bảo vệ đều đạt, dữ liệu đáng tin và mức hỗ trợ không vượt mô hình dự kiến. Đạt mục tiêu không tự động có nghĩa là phải mở rộng, vì có thể còn ràng buộc về năng lực phục vụ. Ngược lại, không đạt mục tiêu cần dẫn đến một lựa chọn cụ thể: sửa trở ngại, thu hẹp phân khúc, thay giả thuyết hoặc dừng hướng đi.

Với mẫu nhỏ hoặc kết quả sát ngưỡng, cần xem cả số lượng tuyệt đối, độ bất định và rủi ro của quyết định. Không nên coi một chênh lệch rất nhỏ là bằng chứng chắc chắn cho mọi lần ra mắt sau. Nếu cần thêm quan sát, hãy nêu trước câu hỏi còn mở và điều kiện kết thúc việc quan sát, thay vì kéo dài thử nghiệm đến khi có một con số thuận lợi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gọi “đăng ba bài, tổ chức sự kiện” là mục tiêu chấp nhận sản phẩm | Nhầm hoạt động đội ngũ với kết quả; có thể hoàn tất mọi việc mà người dùng không nhận giá trị | Giữ chúng trong kế hoạch thực hiện, thêm mục tiêu hành vi: cửa hàng hoàn thành bàn giao có xác nhận và dùng lại trong cửa sổ đã chốt |
| Chọn “mọi doanh nghiệp nhỏ” làm một phân khúc | Không phân biệt nhịp nhu cầu, vai trò và điều kiện dùng; thông điệp và hướng dẫn không phục vụ rõ ai | Ghi tiêu chí kiểm tra trước mở quyền: công việc, tần suất, dữ liệu sẵn có, người cộng tác, quyền và giới hạn hỗ trợ; nêu nhóm ngoài phạm vi |
| Coi số lần bấm xác nhận là số lần nhận bàn giao thành công | Bấm có thể lỗi hoặc gửi lại; hệ thống báo tăng trưởng trong khi trạng thái nghiệp vụ chưa hoàn thành | Chỉ tính trạng thái thành công đã lưu, kiểm tra người nhận khác người tạo và khử trùng theo mã bàn giao |
| Dùng 76/90 thay cho mục tiêu trên 200 cửa hàng | Chọn mẫu số sau khi có kết quả; bỏ mất cửa hàng chưa đạt giá trị đầu tiên và làm đẹp tỷ lệ | Báo riêng 76/200 = 38% là kết quả chính, 76/90 ≈ 84,4% là chẩn đoán có điều kiện; giữ tên và định nghĩa của từng chỉ số |
| Ép người dùng báo cáo tháng quay lại mỗi ngày hoặc chốt quá sớm cho nhóm mở quyền muộn | Nhịp đo không khớp công việc hoặc cơ hội quan sát; người dùng phù hợp bị xem là thất bại | Định nghĩa chu kỳ giá trị trước, báo nhóm đủ cửa sổ riêng với nhóm đang chờ; không kéo dài tùy ý đến khi số liệu đẹp |
| Thấy tỷ lệ sử dụng đạt là mở rộng dù có sự cố sai quyền | Chỉ số chính lấn át rủi ro; mở rộng làm tăng số người bị ảnh hưởng | Xử lý sự cố và bảo vệ dữ liệu trước, chỉ cân nhắc mở rộng khi dữ liệu đáng tin, bảo vệ đạt và năng lực phục vụ được xác nhận |
| Tuyên bố “giới thiệu mới làm tăng sử dụng” chỉ từ hai đợt có tỷ lệ khác nhau | Khác phân khúc, mức hỗ trợ hoặc thời điểm cũng có thể giải thích chênh lệch; đội ngũ đầu tư sai nguyên nhân | Gọi đây là so sánh mô tả, ghi giới hạn; nếu cần kết luận nhân quả, thiết kế so sánh thích hợp thay vì chỉ trừ hai tỷ lệ |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, không cộng gộp mẫu số, ngưỡng hay kết quả. Chỉ dùng dữ kiện từng đề; số liệu đều giả định. Bài 1 luyện mô tả, bài 2 luyện đánh giá số liệu, bài 3 xử lý biên và bài 4 tổng hợp khi còn thiếu bằng chứng.

### Bài 1. Chuyển kế hoạch công việc thành mục tiêu giá trị

Sản phẩm **Đồ Chung** thử danh sách mua sắm cho gia đình. Nhóm chọn trước 60 hộ, mỗi hộ đã có hai người trưởng thành có tài khoản và thường mua sắm hai lần/tuần. Ba phát biểu hiện có là: “gửi một hướng dẫn”, “mở tính năng cho 60 hộ”, “ít nhất 18 hộ hoàn thành danh sách chung ở hai lần mua sắm khác ngày trong 14 ngày đầu”. Một lần hoàn thành hợp lệ yêu cầu hai thành viên khác nhau của hộ đều đánh dấu ít nhất một món trên cùng danh sách và danh sách được đóng thành công; không tính danh sách thử. Nhóm chưa cho phép mở rộng nếu có sự cố chia sẻ danh sách sai hộ đã xác minh.

**Đầu ra yêu cầu:** phân loại ba phát biểu thành hoạt động, đầu ra và kết quả; viết một câu mục tiêu gồm nhóm, hành vi, ngưỡng, thời gian và bảo vệ; tách một bước chuẩn bị khỏi giá trị đầu tiên. Dùng hộ làm đơn vị, mốc đầu 14 ngày là lúc mở quyền, không phải lúc người đầu tiên mở ứng dụng.

### Bài 2. Đọc tỷ lệ chính và điều kiện bảo vệ

Sản phẩm **Hẹn Họp** mở công cụ thống nhất lịch cho 120 đội đã đủ 14 ngày quan sát. Một lịch hợp lệ phải có giờ đã chốt và ít nhất hai thành viên xác nhận; dùng lặp lại là có lịch hợp lệ ở hai tuần quan sát khác nhau. Có 96 đội thấy giới thiệu, 72 đội tạo đề xuất, 54 đội có lịch hợp lệ và 42 đội đạt dùng lặp lại; các tập lồng nhau. Mục tiêu chính là dùng lặp lại ≥40% toàn bộ 120 đội. Điều kiện bảo vệ: lỗi kỹ thuật ≤2% số lần thử có kết quả và đội cần hỗ trợ trực tiếp ≤10% toàn bộ nhóm. Đo được 8 lỗi/500 lần thử, 15 đội cần hỗ trợ; không có sự cố an toàn được xác minh và dữ liệu đã đối soát.

**Đầu ra yêu cầu:** tính tỷ lệ chính, số đội còn thiếu và tỷ lệ lặp lại trong nhóm đã có giá trị đầu tiên; đánh giá riêng hai bảo vệ rồi ra quyết định theo quy tắc chỉ cân nhắc mở rộng khi cả mục tiêu và bảo vệ đều đạt. Viết một câu hỏi tìm trở ngại, không khẳng định nguyên nhân chỉ bằng bảng đếm.

### Bài 3. Kiểm tra biên thời gian, vai trò và sự kiện gửi lại

Ca độc lập **Ca Rõ** có 20 đội trong danh sách mở quyền tại `t0 = 01/06 09:00`, cùng múi giờ UTC+7. Cửa sổ là `[t0, t0 + 7 × 24 giờ)`. Bàn giao hợp lệ phải được tạo và xác nhận thành công trong cửa sổ, chênh lệch không quá 24 giờ, người xác nhận khác người tạo nhưng cùng đội; mỗi mã chỉ tính một lần. Đội đạt dùng lặp lại khi có xác nhận hợp lệ ở ít nhất **hai** ngày lịch khác nhau, khác ngưỡng ba ngày của sản phẩm mẫu. Dữ liệu sau là toàn bộ bản ghi của riêng đội R, đều là việc thật và trạng thái đã lưu:

| Mã | Lúc tạo | Lúc xác nhận | Người tạo → nhận | Ghi chú |
|---|---|---|---|---|
| X1 | 02/06 08:00 | 02/06 09:00 | A → B | Xuất hiện hai bản ghi giống hệt do gửi lại |
| X2 | 03/06 08:00 | 04/06 09:00 | A → B | Một bản ghi |
| X3 | 07/06 08:00 | 07/06 09:00 | A → A | Một bản ghi |
| X4 | 08/06 08:00 | 08/06 09:00 | A → B | Một bản ghi |
| X5 | 06/06 23:50 | 07/06 00:10 | A → B | Một bản ghi |

**Đầu ra yêu cầu:** xác định thời điểm kết thúc cửa sổ; phân loại từng mã hợp lệ/không hợp lệ và giải thích; tính số ngày hợp lệ của R và đóng góp của R vào tử số, mẫu số. Nêu có tính được tỷ lệ dùng lặp lại của cả 20 đội từ bảng này không và vì sao. Cả A và B đều thuộc R, không có trường hợp sai đội trong bảng.

### Bài 4. Thiết kế đợt ra mắt khi chưa có đường cơ sở

Một nhóm chuẩn bị ra mắt tính năng “mẫu báo cáo tuần” trong công cụ quản lý công việc. Chức năng tạo báo cáo từ công việc đã cập nhật, sau đó người quản lý chọn chia sẻ cho thành viên trong nhóm. Nhóm đưa ra mục tiêu ban đầu: “Tăng tương tác với báo cáo và đạt 1.000 lượt xem trang giới thiệu”.

Ba nhóm có thể nhắm đến:

- **Nhóm A:** đội vận hành 8–20 người, có họp tổng kết mỗi tuần, đã cập nhật công việc trong công cụ thường xuyên nhưng đang tổng hợp báo cáo thủ công.
- **Nhóm B:** cá nhân mới đăng ký, chưa tạo dữ liệu công việc, chưa có nhóm cộng tác.
- **Nhóm C:** doanh nghiệp cần báo cáo tài chính có kiểm toán; tính năng hiện tại chỉ tổng hợp tiến độ công việc và chưa phục vụ yêu cầu đó.

Đội ngũ có thể hỗ trợ một đợt ra mắt giới hạn trong bốn tuần. Chưa có dữ liệu đường cơ sở về mức sử dụng mẫu báo cáo mới và chưa có mục tiêu doanh thu được thống nhất. Các dữ kiện này là giả định độc lập với ví dụ cửa hàng, không cộng dồn hai tình huống.

Hãy thực hiện:

1. Chọn phân khúc ưu tiên và giải thích bằng vấn đề, điều kiện sử dụng, khả năng đạt giá trị trong cửa sổ thử.
2. Viết một mục tiêu chính, phân biệt với chỉ số lượt xem trang giới thiệu.
3. Mô tả giá trị đầu tiên và một hành vi lặp lại phù hợp chu kỳ báo cáo tuần.
4. Nêu đơn vị phân tích, mẫu số và cách xử lý nhóm chưa đủ thời gian quan sát.
5. Chọn hai điều kiện bảo vệ và một câu hỏi cần học từ người không sử dụng.
6. Ghi rõ dữ liệu còn thiếu trước khi chốt một ngưỡng số cụ thể.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bốn bài thực hành sau khi tự làm</summary>

**Bài 1.** “Gửi một hướng dẫn” là hoạt động; “mở cho 60 hộ” là đầu ra; “ít nhất 18 hộ hoàn thành ở hai lần mua sắm khác ngày” là kết quả. Mục tiêu có thể viết: “Trong 14 ngày kể từ lúc mở quyền cho 60 hộ đủ điều kiện, có ít nhất 18 hộ (30%) hoàn thành danh sách chung hợp lệ ở hai lần mua sắm khác ngày, đồng thời không có sự cố chia sẻ sai hộ đã xác minh.” Tạo danh sách hoặc mời người thứ hai là chuẩn bị; lần đầu hai thành viên khác nhau đánh dấu món và đóng cùng danh sách thật thành công là giá trị đầu tiên theo định nghĩa đề. Phân biệt này tránh gọi việc mở quyền hay tạo danh sách trống là đã nhận giá trị.

**Bài 2.** Kết quả chính `42/120 = 35%`, thiếu `48 − 42 = 6` đội, tức 5 điểm phần trăm so với 40%. Tỷ lệ có điều kiện `42/54 ≈ 77,8%` chỉ mô tả nhóm đã có lịch hợp lệ, không chứng minh đạt mục tiêu toàn nhóm. Lỗi `8/500 = 1,6%` đạt bảo vệ; hỗ trợ `15/120 = 12,5%` không đạt. Chưa cân nhắc mở rộng vì cả mục tiêu chính lẫn bảo vệ hỗ trợ đều chưa đạt. Có thể hỏi: “Ở lần gần nhất cần chốt lịch, điều gì khiến đội phải nhờ hỗ trợ thay vì hoàn tất trong công cụ?” Câu hỏi tìm sự kiện cụ thể, không mặc định lỗi nằm ở nút bấm hay thiếu nhắc nhở.

**Bài 3.** Cửa sổ kết thúc tại `08/06 09:00`, không gồm chính thời điểm đó. X1 hợp lệ nhưng hai bản ghi chỉ tính một mã/ngày 02/06. X2 không hợp lệ vì mất 25 giờ. X3 không hợp lệ vì người tạo tự xác nhận. X4 không hợp lệ vì xác nhận đúng đầu phải bị loại của cửa sổ. X5 hợp lệ vì chênh 20 phút, cả hai thời điểm trong cửa sổ và khác người; tính ngày xác nhận 07/06, không phải ngày tạo 06/06. R có hai ngày hợp lệ, đạt ngưỡng của ca này nên đóng góp một đội vào tử số và một đội vào mẫu số cố định 20. Chưa tính được tỷ lệ toàn nhóm vì thiếu kết quả 19 đội còn lại; không được coi họ đều thất bại hoặc đều đạt.

**Bài 4.** Gợi ý dưới đây lần lượt đối chiếu sáu yêu cầu của đề:

1. **Lựa chọn phân khúc:** A là điểm bắt đầu phù hợp hơn trong dữ kiện đã cho vì có nhu cầu lặp lại, dữ liệu đầu vào và nhóm cộng tác. B cần vượt qua nhiều bước chuẩn bị trước khi dùng được báo cáo; C có yêu cầu vượt phạm vi sản phẩm hiện tại. Đây là lựa chọn cho đợt ra mắt, không phải xếp hạng giá trị khách hàng vĩnh viễn.

2. **Mục tiêu:** ưu tiên kiểm chứng việc nhóm tạo và sử dụng báo cáo tuần trong công việc thực tế. Có thể viết: “Trong nhóm đội vận hành đủ điều kiện được mở tính năng, xác định tỷ lệ đội tạo và chia sẻ được báo cáo đầu tiên, sau đó lặp lại ở một tuần đủ điều kiện tiếp theo, trong cửa sổ quan sát bốn tuần của từng đội.” Đây là khung mục tiêu; chưa nên tự điền một tỷ lệ thành công như thể đã có căn cứ.

3. **Hành vi:** tạo bản nháp chỉ là bước chuẩn bị. Một định nghĩa giá trị đầu tiên có thể yêu cầu báo cáo được tạo từ dữ liệu thật, được quản lý chia sẻ và có ít nhất một thành viên khác mở xem. Tuy nhiên, “mở xem” vẫn chưa chứng minh báo cáo giúp cuộc họp tốt hơn. Cần trao đổi thêm để hiểu nó có giảm công tổng hợp hoặc giúp nhận ra việc cần xử lý hay không. Hành vi lặp lại nên gắn với tuần báo cáo sau, không ép sử dụng hằng ngày.

4. **Cách đo:** dùng đội làm đơn vị, cố định nhóm đủ điều kiện khi mở quyền. Nêu rõ bốn tuần là 28 ngày kể từ mốc mở tính năng cho từng đội, định nghĩa tuần báo cáo và xử lý báo cáo thử. Nếu các đội được mở quyền lệch ngày, chỉ kết luận kết quả đầy đủ khi từng đội đã đủ cửa sổ; báo cáo riêng phần chưa đủ thời gian.

5. **Điều kiện bảo vệ:** có thể theo dõi việc chia sẻ sai quyền và tỷ lệ báo cáo tạo thất bại do lỗi kỹ thuật. Các ngưỡng cụ thể phải được thống nhất theo mức rủi ro và khả năng vận hành. Một câu hỏi học hỏi tốt là: “Ở kỳ tổng kết gần nhất, điều gì khiến đội vẫn dùng cách tổng hợp cũ dù đã có mẫu báo cáo?” Câu hỏi này tìm bối cảnh và trở ngại thay vì gợi ý rằng người dùng cần được nhắc nhiều hơn.

6. **Dữ liệu còn thiếu:** chất lượng dữ liệu công việc hiện tại, số đội thực sự có nhu cầu báo cáo trong kỳ, mức hỗ trợ cần thiết, kết quả thử nhỏ và điều kiện kinh doanh để việc mở rộng đáng đầu tư. Chưa đủ căn cứ chốt tỷ lệ thì phải ghi đó là quyết định đang mở, không biến một con số tùy chọn thành tiêu chuẩn ngành. Chốt định nghĩa và cách thu dữ liệu trước đợt thử nhỏ; chỉ chốt ngưỡng quyết định khi có căn cứ và trước đợt đánh giá chính.

</details>

## Câu hỏi tự kiểm tra

1. Một tính năng đã phát hành cho tất cả tài khoản có đồng nghĩa đợt ra mắt đã thành công không? Vì sao?
2. Trong hoàn cảnh nào lượt xem trang giới thiệu có thể là chỉ số phù hợp, và nó không chứng minh điều gì về sử dụng sản phẩm?
3. Vì sao cùng một đề xuất giá trị có thể cần hành vi khác nhau cho người sử dụng, người quyết định và người trả tiền?
4. Điều gì có thể xảy ra nếu đội ngũ tăng số lần xác nhận bằng cách tự động xác nhận thay người nhận?
5. Vì sao tăng từ 28% ở đợt trước lên 40% ở đợt mới chưa đủ chứng minh thay đổi trải nghiệm là nguyên nhân?
6. Tại sao cần ghi nhận mức hỗ trợ và tránh thu nội dung chi tiết của bàn giao chỉ để đo việc sử dụng?

<details>
<summary>Mở đáp án sáu câu hỏi tự kiểm tra</summary>

1. Không. Phát hành tạo khả năng truy cập; ra mắt phải đưa một nhóm xác định đến giá trị và có bằng chứng theo mục tiêu đã chọn. Không sử dụng hoặc dùng nhưng không nhận giá trị vẫn có thể xảy ra sau phát hành.
2. Lượt xem đủ điều kiện trong đúng phân khúc có thể giúp đánh giá phân phối thông điệp khi mục tiêu là tiếp cận hoặc nhận biết. Chỉ một lượt xem chưa chứng minh hiểu thông điệp, dùng thử thành công, dùng lặp lại hay trả tiền; cần phép đo tương ứng cho từng kết luận.
3. Các vai trò có quyền, động lực và việc cần làm khác nhau. Người quyết định có thể chấp thuận đổi quy trình, người dùng thực hiện luồng còn người trả tiền phê duyệt chi phí; hướng dẫn chỉ một vai trò có thể làm đứt đường đến giá trị dù những người khác đã sẵn sàng.
4. Số xác nhận tăng nhưng không còn phản ánh một người khác đã chủ động tiếp nhận. Nhóm mất khả năng tin vào trạng thái và có thể bỏ sót công việc; cần sửa luồng giúp người nhận hiểu và xác nhận thật, không làm đẹp chỉ số.
5. Hai đợt có thể khác nhóm người dùng, thời điểm, mức hỗ trợ hoặc cách ghi sự kiện. Chênh lệch là 12 điểm phần trăm về mô tả; kết luận nhân quả cần thiết kế so sánh phù hợp và xem xét độ bất định, không chỉ so hai số.
6. Mức hỗ trợ cho biết kết quả phụ thuộc vào người triển khai đến đâu và có thể mở rộng với chi phí tương tự không. Đo dùng lặp lại thường chỉ cần mã, vai trò, thời điểm và trạng thái; thu cả nội dung bàn giao làm tăng rủi ro lộ thông tin mà không nhất thiết cải thiện phép đo này.

</details>

## Checklist nghiệm thu

- [ ] Phát biểu một kết quả chính cần kiểm chứng và quyết định sẽ đưa ra; tách danh sách kênh hoặc sự kiện khỏi định nghĩa thành công.
- [ ] Mô tả phân khúc bằng công việc, vấn đề, nhịp nhu cầu và điều kiện sử dụng; có tiêu chí nhận/loại kiểm tra được trước triển khai.
- [ ] Ghi vai trò người dùng, người quyết định, người trả tiền và hành vi cần thiết của từng vai trò trong đường đến giá trị.
- [ ] Phân biệt hành vi chuẩn bị, giá trị đầu tiên và dùng lặp lại; điều kiện hoàn thành không chỉ là nhấn nút hoặc xem màn hình.
- [ ] Chốt đơn vị, tử số, mẫu số và danh sách đủ điều kiện; không loại người không dùng để làm tăng tỷ lệ chính.
- [ ] Chốt `t0`, múi giờ, đầu mút cửa sổ và cách báo nhóm chưa đủ quan sát; kiểm thử trường hợp xác nhận đúng lúc hết cửa sổ.
- [ ] Đặt mức mục tiêu kèm căn cứ, ghi rõ phần giả định và thống nhất ngưỡng trước khi đọc kết quả đánh giá.
- [ ] Kiểm tra nguồn sự kiện thành công, quy tắc khử trùng và trường hợp người tạo tự xác nhận; chỉ thu dữ liệu cần cho câu hỏi đo lường.
- [ ] Định nghĩa điều kiện bảo vệ an toàn/chất lượng và năng lực hỗ trợ; ghi người chủ trì và nhánh xử lý khi vượt giới hạn.
- [ ] Báo riêng kết quả toàn nhóm với tỷ lệ có điều kiện; nêu số lượng tuyệt đối, giới hạn bằng chứng và tránh tuyên bố nhân quả ngoài thiết kế.
- [ ] Hoàn tất brief cùng quy tắc mở rộng, sửa rồi thử lại và tạm dừng; ghi bước kế tiếp cho cả kết quả đạt và không đạt.

## Kết luận

Mục tiêu ra mắt, phân khúc ưu tiên và hành vi đích phải mô tả cùng một câu chuyện về giá trị. Mục tiêu nói thay đổi nào đáng theo đuổi; phân khúc chỉ ra ai có vấn đề và điều kiện phù hợp; hành vi cho biết giá trị đó xuất hiện trong thực tế như thế nào.

Trước khi chọn kênh hoặc tăng ngân sách, hãy kiểm tra xem đội ngũ đã có thể trả lời: **Ai cần làm gì, để được lợi gì, trong bao lâu, và kết quả nào khiến chúng ta thay đổi quyết định?** Khi câu trả lời đủ rõ và đo lường nhất quán, đợt ra mắt mới trở thành một bước học hỏi có thể dẫn dắt hướng phát triển sản phẩm.

## Tài liệu tham khảo

1. [Atlassian — Product launch template](https://www.atlassian.com/software/confluence/templates/product-launch). Tra cứu cách ghi mục tiêu, thước đo thành công, chân dung đối tượng và định vị trong cùng một bản kế hoạch ra mắt.
2. [Strategyzer — The Customer Profile](https://www.strategyzer.com/library/the-customer-profile). Tra cứu cách mô tả một phân khúc bằng công việc cần làm, trở ngại và kết quả mong muốn trước khi ghép với lời hứa giá trị.
3. [Google Research — Measuring the User Experience on a Large Scale: User-Centered Metrics for Web Applications](https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/). Tra cứu khung HEART và cách nối mục tiêu trải nghiệm với tín hiệu, chỉ số hành vi của người dùng.

Các nguồn cung cấp khung tham chiếu, không xác nhận các ngưỡng số trong bài. Ngưỡng và dữ liệu của các sản phẩm giả định là thiết kế học tập; khi áp dụng cần kiểm chứng lại theo phân khúc và rủi ro thực tế.
