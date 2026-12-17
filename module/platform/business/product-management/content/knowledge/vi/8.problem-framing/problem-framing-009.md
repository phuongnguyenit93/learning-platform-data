# Xác định ranh giới, giả định và điều kiện của một cơ hội sản phẩm

> **Trọng tâm bài học:** Đóng khung một cơ hội bằng đối tượng, hoàn cảnh, kết quả cần cải thiện, giả định trọng yếu và điều kiện ra quyết định. **Nguyên tắc cốt lõi:** Chỉ kết luận trong ranh giới có bằng chứng; chốt trước cách đo và điều kiện dừng, rồi cập nhật phạm vi có ghi nhận khi học được điều mới.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả một cơ hội bằng nhóm người dùng, hoàn cảnh, kết quả mong muốn và bằng chứng hiện có.
- Phân định phần nằm trong, ngoài và chưa rõ phạm vi mà không lén chốt giải pháp.
- Phân biệt giả định, dữ kiện, ràng buộc, phụ thuộc và điều kiện ra quyết định.
- Chọn giả định cần kiểm chứng trước dựa trên mức ảnh hưởng và độ chắc của bằng chứng.
- Viết các điều kiện tiếp tục, điều chỉnh và dừng có thể quan sát được.
- Cập nhật ranh giới theo bằng chứng mà không để phạm vi mở rộng âm thầm.

## 1. Bối cảnh và phạm vi bài học

Một cơ hội sản phẩm có thể nghe rất hấp dẫn nhưng vẫn quá rộng để kiểm chứng: “giúp doanh nghiệp nhỏ vận hành hiệu quả hơn”, “giảm thời gian làm việc thủ công” hoặc “dùng AI để tăng năng suất”. Nhóm chưa biết phục vụ ai trước, thay đổi kết quả nào, cần tin điều gì và khi nào nên dừng.

Trong quản lý sản phẩm, xác định ranh giới là biến một vùng vấn đề lớn thành một phạm vi có thể học hỏi và ra quyết định. Giả định làm lộ những điều nhóm đang tin nhưng chưa biết chắc. Điều kiện chỉ rõ hoàn cảnh mà cơ hội có thể tạo giá trị, được triển khai và tiếp tục được đầu tư.

Ba việc này nối bước xác định vấn đề với kiểm chứng giả thuyết, định vị sản phẩm, ưu tiên tính năng, lập lộ trình và đánh giá kết quả sau ra mắt. Đầu ra chưa phải bản cam kết xây tính năng, mà là một cơ hội đủ rõ để quyết định nên tìm hiểu hoặc thử nghiệm điều gì tiếp theo.

## 2. Bắt đầu từ cơ hội, không bắt đầu từ danh sách tính năng

### 2.1. Một cấu trúc diễn đạt hữu ích

> Với **[nhóm người dùng]**, khi **[hoàn cảnh hoặc công việc]**, họ gặp **[trở ngại đã quan sát]**, dẫn đến **[hệ quả]**. Có cơ hội giúp họ đạt **[kết quả tốt hơn]**, trong phạm vi **[ranh giới ban đầu]**. Hiện chúng ta biết **[bằng chứng]** và còn cần kiểm chứng **[điều chưa biết quan trọng]**.

Cấu trúc này không phải quy chuẩn bắt buộc. Nó hữu ích vì buộc người viết nêu người dùng, bối cảnh và khoảng trống kiến thức trước khi mô tả sản phẩm.

**Phát biểu thiên về giải pháp:**

> Xây một ứng dụng phân ca tự động cho mọi cửa hàng.

**Phát biểu cơ hội có thể khảo sát:**

> Quản lý cửa hàng nhỏ phải tìm người thay khi một nhân viên báo nghỉ sau khi lịch tuần đã chốt. Có cơ hội giảm công sức phối hợp và thời gian chờ xác nhận người thay. Trước tiên cần hiểu những lần đổi ca trong một cửa hàng; chưa mở rộng sang lập lịch tối ưu cho chuỗi nhiều chi nhánh.

Phát biểu thứ hai vẫn cho phép nhiều hướng giải quyết: thay đổi quy trình, điều phối có hỗ trợ thủ công, cải thiện cách thông báo hoặc phát triển phần mềm. Nhóm chưa giả định rằng tự động hóa là đáp án.

### 2.2. Ba tầng không nên trộn lẫn

| Tầng | Câu hỏi chính | Ví dụ |
|---|---|---|
| Vấn đề | Người dùng đang khó đạt điều gì, trong hoàn cảnh nào? | Quản lý phải nhắn nhiều người để biết ai có thể thay ca. |
| Cơ hội | Nếu vấn đề được cải thiện, giá trị nào có thể xuất hiện cho ai? | Giảm công sức điều phối cho quản lý cửa hàng có đổi ca đột xuất. |
| Giải pháp | Can thiệp nào có thể tạo ra giá trị đó? | Một luồng gửi yêu cầu, phản hồi và xác nhận thay ca. |

Ranh giới cơ hội không đồng nghĩa với phạm vi tính năng của phiên bản đầu. Cơ hội có thể được giữ nguyên trong khi nhóm thay nhiều cách giải quyết. Ngược lại, một nguyên mẫu hoạt động tốt không tự chứng minh rằng cơ hội đáng đầu tư ở quy mô lớn.

## 3. Vẽ ranh giới đủ hẹp để học, đủ rộng để không bỏ mất vấn đề

Ranh giới trả lời: **kết luận của đợt tìm hiểu hoặc thử nghiệm này áp dụng cho ai, trong hoàn cảnh nào và đến đâu?**

### 3.1. Các chiều cần xem xét

| Chiều ranh giới | Câu hỏi cần làm rõ | Một cách giới hạn |
|---|---|---|
| Nhóm người dùng | Ai là người gặp vấn đề, sử dụng, quyết định mua và chịu tác động? | Quản lý một cửa hàng; nhân viên là người phản hồi; chủ cửa hàng có thể là người mua. |
| Hoàn cảnh | Vấn đề xuất hiện khi nào? | Sau khi lịch tuần đã chốt, trước khi ca cần thay bắt đầu. |
| Công việc | Người dùng đang cố hoàn thành việc gì? | Tìm và xác nhận người thay phù hợp. |
| Điểm bắt đầu và kết thúc | Đoạn hành trình nào được nghiên cứu? | Từ lúc quản lý ghi nhận yêu cầu đến lúc có xác nhận cuối cùng. |
| Loại trường hợp | Trường hợp nào được tính, trường hợp nào tách riêng? | Đổi ca trong cùng cửa hàng; chưa tính điều chuyển liên chi nhánh. |
| Kết quả | Giá trị nào muốn cải thiện, tác hại nào phải tránh? | Giảm công sức điều phối nhưng không tăng số ca xác nhận sai. |
| Môi trường | Kênh, thiết bị và quy trình nào liên quan? | Người tham gia hiện có thể nhận thông báo trên điện thoại. |
| Thời gian | Khoảng quan sát và thời gian tạo giá trị là gì? | Thử nghiệm ngắn hạn để học về đổi ca, chưa kết luận về giữ chân cả năm. |
| Thị trường và vận hành | Bối cảnh thương mại nào được xem xét? | Cửa hàng độc lập; chưa suy rộng sang hệ thống nhượng quyền. |

Không phải cơ hội nào cũng cần giới hạn theo mọi chiều. Chỉ ghi những chiều có thể làm thay đổi cách tuyển người, thiết kế phép thử hoặc diễn giải kết quả.

### 3.2. Dùng ba vùng thay vì chỉ một danh sách loại trừ

1. **Trong phạm vi:** được đưa vào quan sát, thử nghiệm và kết luận chính.
2. **Ngoài phạm vi:** chưa được giải quyết hoặc chưa có cơ sở kết luận ở lần này.
3. **Chưa rõ:** phải xác minh trước khi phân loại; nêu người phụ trách và cách giải quyết.

“Chưa rõ” giúp tránh loại một nhóm chỉ vì thiếu dữ liệu. Ví dụ, chưa biết nhân viên thời vụ có cùng nhu cầu với nhân viên cố định thì cần ghi thành câu hỏi tuyển mẫu, không mặc nhiên gộp hoặc loại họ.

**Ngoài phạm vi không có nghĩa là không quan trọng.** Tiền lương có thể nằm ngoài can thiệp đổi ca nhưng vẫn là yếu tố ảnh hưởng đến động lực nhận ca. Nhóm cần ghi nhận ảnh hưởng đó khi diễn giải kết quả.

### 3.3. Ranh giới không được che mất tác động

Nếu thử nghiệm chỉ tuyển quản lý, vẫn phải xem cách can thiệp ảnh hưởng đến nhân viên. Nếu quản lý tiết kiệm thời gian bằng cách tạo thêm hàng loạt thông báo cho nhân viên, cơ hội chưa chắc tạo giá trị ròng.

Khi đặt phạm vi, luôn hỏi:

- Ai không trực tiếp dùng công cụ nhưng phải làm thêm việc?
- Ai có thể bị loại khỏi trải nghiệm vì thiết bị, khả năng tiếp cận hoặc giờ làm?
- Công việc có thật sự giảm, hay chỉ được chuyển cho một nhóm khác hoặc cho đội vận hành?
- Kết quả tốt trong phạm vi này có phụ thuộc vào một nguồn lực không thể mở rộng không?

## 4. Phân biệt những loại phát biểu dễ bị nhầm

| Loại | Ý nghĩa | Ví dụ | Cách xử lý |
|---|---|---|---|
| Dữ kiện hoặc quan sát | Điều đã ghi nhận, có nguồn và phạm vi cụ thể. | Trong các cuộc phỏng vấn của đợt nghiên cứu, quản lý mô tả việc nhắn riêng từng nhân viên. | Ghi nguồn, thời điểm, mẫu và giới hạn. |
| Giả định | Điều đang được coi là đúng để lập luận, nhưng bằng chứng chưa đủ cho quyết định. | Nhân viên sẵn sàng phản hồi qua một luồng chung. | Nêu cách kiểm chứng và dấu hiệu bác bỏ. |
| Ràng buộc | Giới hạn phải tuân thủ trong phạm vi quyết định hiện tại. | Chưa được kết nối dữ liệu chấm công thật trong thử nghiệm. | Xác nhận nguồn, người có thẩm quyền và thời hạn hiệu lực. |
| Phụ thuộc | Điều cần một bên, hệ thống hoặc sự kiện khác cung cấp. | Chủ cửa hàng cần cho phép nhóm tuyển người tham gia. | Nêu người sở hữu, thời điểm cần và phương án nếu không có. |
| Điều kiện áp dụng | Hoàn cảnh mà nhận định hoặc cách thử có ý nghĩa. | Luồng thay ca được thử ở nơi đã có lịch tuần được chốt trước. | Ghi rõ trong tuyển mẫu và diễn giải kết quả. |
| Điều kiện ra quyết định | Bằng chứng hoặc giới hạn dùng để chọn bước tiếp theo. | Chỉ mở rộng phép thử nếu công sức điều phối giảm và không có xác nhận thay ca sai. | Chốt cách đo, thời điểm xem xét và hành động tương ứng. |

### 4.1. Dữ kiện cũng có giới hạn

“Bốn trong sáu quản lý được phỏng vấn gặp đổi ca đột xuất tuần trước” là một quan sát về sáu người đó. Nó không tự chứng minh rằng hai phần ba thị trường có nhu cầu, cũng không chứng minh mức sẵn lòng trả tiền.

Một nguồn dữ liệu có thể hỗ trợ một phát biểu nhưng không hỗ trợ phát biểu khác. Nhật ký thao tác có thể cho thấy số lần mở màn hình, nhưng chưa cho biết vì sao người dùng phải mở nhiều lần.

### 4.2. Không biến mong muốn nội bộ thành ràng buộc bất biến

“Ra mắt trong tháng này” có thể là mục tiêu kinh doanh có thể thương lượng, không phải giới hạn tự nhiên. “Phải dùng công nghệ hiện có” có thể là một lựa chọn triển khai cần được xác nhận, không phải đặc điểm của vấn đề người dùng.

Với mỗi ràng buộc, hỏi: ai xác nhận, vì sao cần giữ, ảnh hưởng đến quyết định nào và khi nào được xem xét lại? Không tự kết luận về nghĩa vụ pháp lý hoặc quy tắc lao động; nếu chúng chi phối cơ hội, cần người có chuyên môn xác nhận phạm vi áp dụng.

### 4.3. Một phát biểu có thể chứa nhiều lớp

> Chúng ta cần thông tin nhân viên luôn được cập nhật để tự động chọn người thay.

Câu này nên được tách ra:

- **Giả định dữ liệu:** thông tin về khả năng nhận ca có thể được cập nhật đủ kịp thời.
- **Phụ thuộc:** có người chịu trách nhiệm cập nhật hoặc cung cấp dữ liệu.
- **Điều kiện áp dụng:** người được đề xuất phải đáp ứng quy tắc nhận ca của cửa hàng.
- **Lựa chọn giải pháp:** tự động chọn người thay, chưa phải điều bắt buộc của cơ hội.

Tách lớp giúp nhóm không xây một tính năng phức tạp chỉ để đáp ứng một giả định chưa được kiểm chứng.

## 5. Đưa giả định ra ánh sáng và chọn điều cần học trước

### 5.1. Tìm giả định bằng cách đi ngược từ kết quả mong muốn

Giả sử nhóm mong muốn giảm thời gian điều phối thay ca. Hãy hỏi: “Để kết quả đó xảy ra, những điều gì phải đúng?”

| Nhóm giả định | Câu hỏi mẫu |
|---|---|
| Vấn đề và nhu cầu | Đổi ca gây đủ khó khăn để người dùng muốn thay đổi cách làm không? |
| Hành vi và khả năng sử dụng | Nhân viên có nhận biết, hiểu và phản hồi yêu cầu trong hoàn cảnh làm việc thực tế không? |
| Giá trị cho các bên | Người quản lý được lợi nhưng nhân viên có bị tăng gánh nặng không? |
| Khả thi | Quy trình có thể ghi nhận đúng người xác nhận và xử lý yêu cầu trùng không? |
| Vận hành | Ai xử lý yêu cầu bỏ ngỏ, phản hồi muộn hoặc hủy sau xác nhận? |
| Kinh doanh | Người quyết định mua có coi lợi ích đủ lớn so với chi phí không? |
| Tin cậy và chấp nhận | Các bên có hiểu ai được xem thông tin và ai có quyền quyết định cuối cùng không? |

Không cần tạo danh sách càng dài càng tốt. Chọn các giả định mà nếu sai, nhóm sẽ đổi nhóm người dùng, đổi cách giải quyết hoặc ngừng đầu tư.

### 5.2. Viết giả định để có thể bị bác bỏ

**Quá mơ hồ:** “Người dùng thích sự tiện lợi.”

**Rõ hơn:** “Trong các cửa hàng tham gia phép thử, nhân viên sẽ phản hồi yêu cầu thay ca qua luồng chung mà không cần quản lý nhắn riêng nhắc lại.”

Giả định tốt nêu:

- Đối tượng và hoàn cảnh.
- Hành vi hoặc kết quả dự kiến.
- Bằng chứng đang có, nếu có.
- Quan sát nào sẽ khiến nhóm giảm niềm tin.
- Quyết định sẽ bị ảnh hưởng nếu giả định sai.

Một câu trả lời “có thể sẽ dùng” trong phỏng vấn chỉ hỗ trợ mức quan tâm được nói ra. Nó không thay thế bằng chứng hành vi sử dụng khi xuất hiện một ca cần đổi thật.

### 5.3. Ưu tiên theo ảnh hưởng và khoảng trống bằng chứng

|  | Bằng chứng còn yếu | Bằng chứng tương đối phù hợp với quyết định hiện tại |
|---|---|---|
| Nếu sai, cơ hội bị ảnh hưởng lớn | Kiểm chứng sớm; cân nhắc phép thử nhỏ và có khả năng thay đổi quyết định. | Theo dõi điều kiện áp dụng, tránh mặc nhiên coi đúng ở mọi phân khúc. |
| Nếu sai, ảnh hưởng nhỏ | Ghi lại; chưa nhất thiết thử trước. | Có thể dùng làm giả định làm việc và rà lại khi hoàn cảnh đổi. |

Không cần gán xác suất chính xác giả tạo hoặc nhân các điểm số tùy ý. Nếu nhóm dùng thang điểm để thảo luận, hãy giữ phần giải thích và nguồn bằng chứng bên cạnh điểm. Một giả định về quyền tiếp cận dữ liệu có thể phải làm rõ trước vì chặn mọi thử nghiệm, dù nó không trực tiếp tạo giá trị cho người dùng.

Một mẫu sổ giả định ngắn:

| Mã | Phát biểu | Bằng chứng hiện có | Nếu sai | Cách học tiếp | Người phụ trách |
|---|---|---|---|---|---|
| A1 | Nhân viên phản hồi qua luồng chung mà không cần nhắc riêng. | Mới có nhận định của quản lý. | Cách can thiệp chưa giảm công điều phối. | Quan sát hành vi trong phép thử có đồng ý tham gia. | Người phụ trách nghiên cứu |
| A2 | Chủ cửa hàng coi công sức tiết kiệm được là đủ giá trị để trả phí. | Chưa có bằng chứng. | Cần xem lại mô hình kinh doanh hoặc phân khúc. | Trao đổi về quyết định mua sau khi đã làm rõ lợi ích. | Người phụ trách sản phẩm |

## 6. Viết điều kiện rõ ràng thay cho lời hứa mơ hồ

### 6.1. Phân biệt điều kiện cần và bằng chứng đủ cho bước tiếp theo

- **Điều kiện cần:** nếu thiếu thì một phép thử hoặc phương án không thực hiện được như dự kiến. Ví dụ, có quyền tuyển người và sự đồng ý tham gia trước khi thu thập nhật ký.
- **Bằng chứng đủ cho quyết định cụ thể:** mức bằng chứng nhóm chấp nhận để tiến thêm một bước. Ví dụ, kết quả thử nhỏ đủ để mở rộng sang đợt nghiên cứu tiếp, chưa đủ để ra mắt toàn thị trường.

Có quyền truy cập dữ liệu không chứng minh có nhu cầu. Có nhu cầu không chứng minh giải pháp khả thi. Một phép thử có kết quả tốt không chứng minh mô hình kinh doanh đã hoạt động.

### 6.2. Bốn loại điều kiện nên viết trước khi thử

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Điều kiện bắt đầu | Bảo đảm phép thử phù hợp và có thể thực hiện. | Đã thống nhất quy trình xác nhận, người phụ trách và cách bảo vệ dữ liệu. |
| Điều kiện thành công | Xác định kết quả chính cần cải thiện. | Công sức điều phối cho mỗi yêu cầu giảm so với đường cơ sở theo quy tắc đo đã chốt. |
| Chỉ số bảo vệ | Không đánh đổi kết quả chính bằng tác hại khó chấp nhận. | Không gửi xác nhận cuối cùng cho hai người cùng nhận một ca. |
| Điều kiện dừng hoặc đổi hướng | Tránh tiếp tục chỉ vì đã tốn công. | Tạm dừng khi có xác nhận sai; xem lại cách can thiệp nếu vẫn cần nhắc riêng liên tục. |

Với điều kiện quan trọng, bổ sung sáu thông tin: **đo gì, trên ai, trong khoảng nào, lấy dữ liệu ở đâu, ai xem xét, quyết định nào theo sau**.

### 6.3. Đặt ngưỡng theo quyết định và chất lượng đo

Ngưỡng nên được chốt trước khi xem kết quả để giảm việc chọn cách diễn giải có lợi cho ý tưởng. Tuy vậy, ngưỡng không thay thế hiểu biết về dữ liệu:

- Mẫu quá nhỏ hoặc quá ít tình huống có thể khiến kết luận chưa rõ, dù số đo có vẻ tốt.
- So sánh trước và sau có thể bị ảnh hưởng bởi khác biệt loại ca, mùa vụ hoặc thay đổi nhân sự.
- Việc nhà nghiên cứu hỗ trợ rất sát có thể tạo kết quả không lặp lại khi vận hành bình thường.
- Sự cố hiếm không xuất hiện trong một đợt thử không có nghĩa là rủi ro đã được loại bỏ.

Cho phép kết quả **chưa đủ thông tin**. Khi đó, quyết định đúng có thể là bổ sung quan sát hoặc thiết kế lại phép thử, không phải cố phân loại thành công hay thất bại.

### 6.4. Sơ đồ từ khung cơ hội đến quyết định

```mermaid
flowchart TD
    A["Mô tả người dùng, hoàn cảnh và kết quả"] --> B["Đặt bằng chứng cạnh phát biểu cơ hội"]
    B --> C["Chốt trong, ngoài và chưa rõ phạm vi"]
    C --> D["Chọn giả định rủi ro cao, bằng chứng yếu"]
    D --> E{"Đủ quyền hạn, nguồn lực và cách đo?"}
    E -->|Chưa| F["Làm rõ phụ thuộc trước khi thử"]
    F --> E
    E -->|Đủ| G["Chốt ngưỡng và thực hiện phép thử nhỏ"]
    G --> H{"Có vi phạm chỉ số bảo vệ?"}
    H -->|Có| I["Tạm dừng, xử lý tác hại và sửa thiết kế"]
    H -->|Không| J{"Dữ liệu đủ, hợp lệ và kết quả đạt?"}
    J -->|Chưa đủ dữ liệu| K["Bổ sung quan sát, chưa kết luận"]
    J -->|Không đạt| L["Điều chỉnh giả định hoặc dừng hướng thử"]
    J -->|Đạt| M["Xem xét bước học tiếp trong phạm vi đã thử"]
    K --> B
    L --> C
    M --> D
```

Sơ đồ có nhánh dừng an toàn trước nhánh đánh giá hiệu quả: một chỉ số chính đẹp không bù được sự cố bảo vệ. Vòng quay lại buộc nhóm xem xét bằng chứng hoặc ranh giới, không chỉ chỉnh ngưỡng cho vừa kết quả.

## 7. Sản phẩm mẫu: cơ hội giảm công sức xử lý đổi ca

Tình huống sau là **giả định dùng để học**, không phải dữ liệu thị trường hay bộ dữ liệu thực hành được cung cấp từ doanh nghiệp.

### 7.1. Dữ kiện đầu vào của tình huống

Một nhóm sản phẩm đang tìm hiểu cách quản lý cửa hàng xử lý việc tìm người thay sau khi lịch tuần đã chốt.

- Nhóm phỏng vấn sáu quản lý cửa hàng độc lập. Bốn người kể rằng tuần trước họ đã xử lý ít nhất một yêu cầu đổi ca đột xuất.
- Ba cửa hàng đồng ý ghi nhật ký trong hai tuần. Mỗi cửa hàng có từ 10 đến 20 nhân viên và đã có lịch tuần được chốt trước.
- Nhật ký ghi nhận tổng cộng 30 yêu cầu thuộc phạm vi: phát sinh trong cùng cửa hàng, trước lúc ca bắt đầu và cần quản lý tìm người thay.
- Tổng thời gian quản lý chủ động xử lý 30 yêu cầu là 360 phút. Thời gian chủ động gồm đọc, nhắn, gọi và cập nhật xác nhận; không tính khoảng chờ không thao tác.
- Chưa có dữ liệu về mức sẵn lòng trả tiền, chi phí vận hành giải pháp hoặc thay đổi lâu dài trong hành vi nhân viên.

**Đường cơ sở mô tả:** 360 / 30 = **12 phút chủ động xử lý cho mỗi yêu cầu**. Đây là trung bình của 30 yêu cầu đã ghi, không phải thời gian chờ để tìm được người thay và không đại diện cho mọi cửa hàng.

### 7.2. Viết bản mô tả cơ hội

> Với quản lý cửa hàng độc lập đã chốt lịch tuần, các yêu cầu đổi ca phát sinh khiến họ phải liên hệ và theo dõi phản hồi của nhiều nhân viên. Trong ba cửa hàng ghi nhật ký, thời gian xử lý chủ động trung bình là 12 phút trên mỗi yêu cầu. Có cơ hội giảm công sức điều phối mà vẫn giữ xác nhận người thay rõ ràng. Giai đoạn đầu tập trung vào đổi ca trong cùng cửa hàng; cần kiểm chứng cách nhân viên phản hồi và giá trị mà chủ cửa hàng cảm nhận trước khi quyết định xây sản phẩm đầy đủ.

Phát biểu không suy từ sáu cuộc phỏng vấn ra quy mô thị trường. Nó cũng không coi việc tiết kiệm thời gian đã được chứng minh trước khi có can thiệp.

### 7.3. Chốt ranh giới lần thử đầu

| Trong phạm vi | Ngoài phạm vi lần này | Chưa rõ, cần xác minh |
|---|---|---|
| Ba cửa hàng đang tham gia nghiên cứu; nhân viên được mời tham gia tự nguyện. | Chuỗi nhiều chi nhánh và điều chuyển người giữa cửa hàng. | Nhân viên thời vụ có quy trình xác nhận khác không? |
| Yêu cầu đổi ca phát sinh sau khi lịch tuần chốt và trước khi ca bắt đầu. | Xếp lịch tuần từ đầu và tối ưu tổng giờ làm. | Yêu cầu phát sinh sát giờ có cần cơ chế xử lý riêng không? |
| Tìm người thay và ghi nhận xác nhận cuối cùng. | Tính lương, chấm công và xử lý tranh chấp lao động. | Ai có quyền phê duyệt cuối cùng tại từng cửa hàng? |
| Công sức điều phối và chất lượng xác nhận. | Kết luận về doanh thu hoặc giữ chân dài hạn. | Tần suất đổi ca có ổn định qua các tuần không? |

Các điểm chưa rõ phải được giải quyết nếu ảnh hưởng đến việc tuyển tình huống hoặc xác nhận người thay. Nhóm không được tính một trường hợp vào mẫu rồi quyết định loại nó chỉ vì kết quả không thuận lợi.

### 7.4. Ghi ràng buộc và phụ thuộc

- **Ràng buộc của đợt thử:** không tích hợp hệ thống lương hoặc chấm công thật; chỉ thu thông tin tối thiểu cần cho việc điều phối và đo lường.
- **Phụ thuộc:** từng cửa hàng cử một người xác nhận cuối cùng; nhóm nghiên cứu có người trực hỗ trợ theo lịch đã thống nhất.
- **Điều kiện bắt đầu:** người tham gia hiểu cách thử, cách rút lui và ai được xem dữ liệu; quy trình xử lý hủy hoặc phản hồi trùng đã được thống nhất.
- **Giới hạn kết luận:** nếu có người hỗ trợ thủ công phía sau, phải ghi rõ công sức đó. Kết quả chỉ cho biết giá trị của quy trình được hỗ trợ, chưa chứng minh khả năng tự động hóa.

### 7.5. Chọn giả định rủi ro nhất

Giả định được chọn để kiểm chứng trước:

> Nhân viên có thể phản hồi qua luồng chung đủ rõ để quản lý giảm số lần nhắc riêng, đồng thời vẫn biết chính xác ai đã được xác nhận thay ca.

Nếu giả định sai, phần lớn công điều phối vẫn còn hoặc lỗi xác nhận tăng. Nhóm nên học điều này trước khi đầu tư thuật toán phân ca hay tích hợp nhiều hệ thống.

Nhóm có thể thử một luồng yêu cầu và phản hồi đơn giản, có người hỗ trợ thủ công được công khai với người tham gia. Quản lý vẫn phê duyệt cuối cùng; không thay đổi lịch thật khi chưa được người có quyền xác nhận. Đây là phép thử một cơ chế phối hợp, chưa phải quyết định xây một ứng dụng riêng.

### 7.6. Chốt cách đo và quy tắc quyết định

Các ngưỡng dưới đây là **lựa chọn minh họa cho tình huống học tập**, không phải chuẩn chung của ngành:

| Thành phần | Quy ước minh họa |
|---|---|
| Thời gian quan sát | Hai tuần thử, cùng ba cửa hàng. |
| Mức dữ liệu tối thiểu để xem xét | Ít nhất 20 yêu cầu đủ điều kiện được ghi nhận; nếu ít hơn, kết luận chưa đủ thông tin. Mức này không bảo đảm ý nghĩa thống kê. |
| Chỉ số chính | Tổng phút quản lý chủ động xử lý chia tổng số yêu cầu đủ điều kiện đã ghi nhận, kể cả yêu cầu chưa tìm được người thay khi kết thúc theo dõi. |
| Ngưỡng xem xét tiếp tục | Chỉ số chính không quá 9 phút/yêu cầu, tương ứng giảm ít nhất 25% so với đường cơ sở 12 phút/yêu cầu. |
| Chỉ số bảo vệ bắt buộc | Không có xác nhận sai người hoặc hai xác nhận cuối cùng cho cùng một ca do luồng thử gây ra. Nếu có, tạm dừng luồng thử để xử lý và xem lại thiết kế. |
| Dữ liệu bổ trợ | Số yêu cầu có nhắc riêng, số yêu cầu chưa giải quyết, số phản hồi trễ, công sức hỗ trợ thủ công và phản ánh của nhân viên. |
| Người xem xét | Người phụ trách sản phẩm cùng đại diện cửa hàng vào cuối phép thử; sự cố bảo vệ được xử lý ngay khi phát hiện. |

Để tránh làm đẹp chỉ số bằng cách bỏ các trường hợp khó, nhóm giữ mọi yêu cầu đủ điều kiện trong nhật ký và ghi trạng thái cuối kỳ. Một yêu cầu không có người nhận có thể tốn ít thời gian quản lý nhưng vẫn không giải quyết được vấn đề, nên phải đọc chỉ số công sức cùng tỷ lệ chưa giải quyết và phản ánh của các bên. Nếu những kết quả bổ trợ xấu đi đáng kể, chưa được kết luận nên mở rộng chỉ vì đạt ngưỡng 9 phút.

Với số liệu đường cơ sở, phép tính ngưỡng là:

```text
Mức giảm kỳ vọng để xem xét bước tiếp = 12 × 25% = 3 phút/yêu cầu
Ngưỡng chỉ số chính = 12 − 3 = 9 phút/yêu cầu
```

Mức giảm 25% cần được xem là tiêu chí học tập đã chọn trước. Trong dự án thật, nhóm cần giải thích vì sao mức thay đổi đó đáng giá so với chi phí và có thể đo đủ tin cậy.

### 7.7. Diễn giải ba hướng kết quả

| Quan sát sau phép thử | Điều có thể nói | Bước tiếp phù hợp |
|---|---|---|
| Dữ liệu đủ và hợp lệ, công sức đạt ngưỡng giảm đã chốt, không có sự cố bảo vệ, các kết quả bổ trợ không xấu đi rõ rệt. | Có tín hiệu ban đầu rằng quy trình hỗ trợ tạo giá trị trong phạm vi đã thử. | Kiểm tra công sức vận hành, thử rộng hơn và nghiên cứu quyết định mua; chưa vội ra mắt đại trà. |
| Công sức không giảm vì nhân viên vẫn chỉ phản hồi khi được nhắc riêng. | Giả định về hành vi chưa được hỗ trợ trong bối cảnh này. | Tìm nguyên nhân, xem lại cơ chế phối hợp hoặc chọn hoàn cảnh khác có căn cứ. |
| Quá ít yêu cầu hoặc nhật ký thiếu nhiều. | Chưa đủ dữ liệu để đánh giá chỉ số theo quy ước. | Sửa cách ghi nhận hoặc kéo dài quan sát nếu còn phù hợp; không tuyên bố thành công. |

Không coi chênh lệch trước và sau là tác động nhân quả chắc chắn. Nhóm cần kiểm tra sự khác nhau về độ khó của yêu cầu, mức hỗ trợ và bối cảnh hai giai đoạn. Nếu quyết định tiếp theo có chi phí cao, mức bằng chứng cần mạnh hơn một phép thử nhỏ như trên.

### 7.8. Phiếu quyết định hoàn chỉnh và nhánh ngoại lệ

Tổng hợp các mục 7.1–7.7 thành **phiếu cơ hội CH-01, phiên bản 0.1** để người không dự buổi thảo luận vẫn có thể dùng ra quyết định:

| Trường | Nội dung đã chốt cho lần thử minh họa |
|---|---|
| Cơ hội và người được phục vụ | Giảm công sức tìm, theo dõi và xác nhận người thay ca cho quản lý tại ba cửa hàng độc lập có lịch tuần đã chốt. Nhân viên là người phản hồi; chủ cửa hàng là bên cần nghiên cứu quyết định mua. |
| Căn cứ và khoảng trống | Nhật ký đường cơ sở: 360 phút chủ động / 30 yêu cầu = 12 phút/yêu cầu. Chưa biết hành vi phản hồi qua luồng chung, chi phí vận hành và mức sẵn lòng trả phí. |
| Phạm vi và giới hạn | Cùng cửa hàng, yêu cầu phát sinh sau khi chốt lịch và trước lúc ca bắt đầu. Không thử dự đoán nghỉ, điều chuyển liên chi nhánh, tính lương hoặc chấm công. Trường hợp sát giờ và quyền phê duyệt phải được làm rõ trước khi nhận vào thử. |
| Giả định và phép thử | Nhân viên phản hồi qua luồng chung giúp giảm nhắc riêng nhưng vẫn xác nhận đúng người. Thử quy trình có hỗ trợ thủ công công khai trong hai tuần; quản lý giữ quyền phê duyệt cuối cùng. |
| Điều kiện bắt đầu | Từng cửa hàng có người xác nhận cuối cùng và quy trình hủy, phản hồi trùng; người tham gia được thông tin và tự nguyện; chỉ thu dữ liệu tối thiểu; có người ghi nhật ký và hỗ trợ theo lịch. Thiếu điều kiện nào thì chưa bắt đầu phần liên quan. |
| Đo và trách nhiệm | Người phụ trách nghiên cứu tổng hợp mọi yêu cầu đủ điều kiện, tổng phút chủ động, trạng thái cuối kỳ, nhắc riêng, công sức hỗ trợ và sự cố. Người phụ trách sản phẩm cùng đại diện cửa hàng xem xét cuối hai tuần; xử lý sự cố bảo vệ ngay khi phát hiện. |
| Quyết định hiện tại | Chỉ thử cơ chế phối hợp có giới hạn khi đủ điều kiện bắt đầu. Chưa cam kết xây ứng dụng hoàn chỉnh hay triển khai rộng. |

Áp dụng bảng quyết định theo **thứ tự từ trên xuống**; dữ liệu “không biết” không được ghi thành “không có sự cố”:

| Khi quan sát thấy | Hành động | Lý do |
|---|---|---|
| Có xác nhận sai hoặc hai xác nhận cuối cùng do luồng thử gây ra. | Tạm dừng luồng thử, xác minh người nhận ca với người có thẩm quyền và ghi sự cố trước khi sửa thiết kế. | Bảo vệ lịch thật và người tham gia quan trọng hơn mức giảm công sức. |
| Nhật ký thiếu đến mức không tính được chỉ số hoặc chưa xác minh được sự cố. | Kết luận chưa đủ thông tin; sửa cách ghi nhận, không dùng số trung bình để tuyên bố đạt. | Không thể đánh giá điều kiện bằng dữ liệu không kiểm tra được. |
| Có dưới 20 yêu cầu đủ điều kiện trong hai tuần. | Chưa kết luận theo ngưỡng; cân nhắc thêm quan sát với điều kiện đã thống nhất. | Mức dữ liệu tối thiểu của đợt thử chưa đạt, dù chỉ số có thể dưới 9 phút. |
| Có ít nhất 20 yêu cầu, chỉ số chính trên 9 phút/yêu cầu. | Xem lại hành vi nhắc riêng và giả định phối hợp; điều chỉnh hoặc dừng hướng thử, không mở rộng chỉ vì có giảm so với đường cơ sở. | Chưa đạt mức cải thiện đã chọn trước. |
| Có ít nhất 20 yêu cầu, chỉ số không quá 9 phút nhưng kết quả bổ trợ xấu đi rõ rệt hoặc chưa đánh giá được. | Hoãn quyết định mở rộng, điều tra yêu cầu chưa giải quyết và gánh nặng cho nhân viên, đội hỗ trợ. | Tiết kiệm công cho quản lý chưa chứng minh có giá trị ròng. |
| Có ít nhất 20 yêu cầu, không quá 9 phút, không có sự cố bảo vệ, kết quả bổ trợ được rà soát và không xấu đi rõ rệt. | Xem xét bước thử rộng hơn và nghiên cứu mua, cùng chi phí vận hành; chưa ra mắt đại trà. | Đây chỉ là tín hiệu trong phạm vi thử, không phải bằng chứng tổng quát. |

**Nhánh biên phản hồi trùng:** Nếu hai nhân viên cùng đồng ý, cả hai phản hồi chỉ là ứng viên; người có quyền xác nhận chọn một người và thông báo trạng thái rõ ràng cho các bên. Nếu một phản hồi đến sau khi ca đã được xác nhận, không tạo xác nhận thứ hai. Giữ yêu cầu và thời gian xử lý ngoại lệ trong nhật ký, không loại khỏi mẫu vì khó xử lý. Nếu đã gửi hai xác nhận cuối cùng, áp dụng ngay dòng đầu bảng quyết định.

**Ba lựa chọn thiết kế và lý do:**

1. Giới hạn cùng cửa hàng giữ ổn định cơ chế phê duyệt để học giả định phối hợp; chưa phải tuyên bố các chi nhánh khác không có nhu cầu.
2. Dùng phút chủ động thay vì thời gian chờ vì cơ hội nhắm vào công sức quản lý; vẫn theo dõi yêu cầu chưa giải quyết để không đánh tráo mục tiêu thành “ít thao tác là tốt”.
3. Giữ quyền xác nhận của quản lý và ghi công hỗ trợ thủ công giúp thử với mức cam kết thấp, đồng thời tránh suy kết quả thành khả năng tự động hóa đã được chứng minh.

**Khép vòng minh họa:** Giả sử cuối đợt thử có 24 yêu cầu đủ điều kiện, nhật ký đầy đủ, tổng 228 phút chủ động và không có sự cố bảo vệ đã ghi nhận. Chỉ số là 228 / 24 = **9,5 phút/yêu cầu**, giảm (12 − 9,5) / 12 ≈ **20,8%**, chưa đạt mức giảm 25%. Người phụ trách ghi quyết định “chưa mở rộng; phân tích nhắc riêng và công hỗ trợ, điều chỉnh cơ chế rồi quyết định có thử lại hay dừng”. Kết quả này không được đổi nhãn thành đạt bằng cách hạ ngưỡng sau khi đo; cũng chưa cho phép kết luận không còn rủi ro xác nhận trong tương lai.

## 8. Quy trình thực hiện trong một buổi làm việc nhóm

Một buổi thảo luận chỉ tạo được khung ban đầu; bằng chứng mới quyết định khung đó có đứng vững không.

### Bước 1: Thu gọn phát biểu cơ hội

Viết một đoạn có đối tượng, hoàn cảnh, trở ngại, hệ quả và kết quả muốn cải thiện. Gạch dưới những từ quá rộng như “mọi”, “nhanh”, “tốt hơn”, “thông minh”; thay chúng bằng mô tả có thể quan sát.

### Bước 2: Đặt bằng chứng bên cạnh phát biểu

Ghi những gì đã quan sát, từ đâu và trong phạm vi nào. Nếu chưa có bằng chứng, ghi “chưa biết”, không dùng sự đồng thuận của nhóm làm bằng chứng nhu cầu.

### Bước 3: Vẽ trong, ngoài và chưa rõ

Dùng các chiều ranh giới phù hợp. Kiểm tra cả người trực tiếp sử dụng, người mua và người chịu tác động. Mỗi mục ngoài phạm vi nên có lý do ngắn, chẳng hạn “khác quy trình phê duyệt, cần nghiên cứu riêng”.

### Bước 4: Tách giả định, ràng buộc và phụ thuộc

Với mỗi câu “phải”, “chắc chắn”, “ai cũng” hoặc “chỉ cần”, hỏi xem đó là điều đã biết, quyết định tạm thời hay giả định. Xác nhận nguồn của giới hạn bắt buộc.

### Bước 5: Chọn điều chưa biết có thể đổi quyết định

Chọn một hoặc vài giả định có ảnh hưởng lớn và ít bằng chứng. Nêu rõ nếu giả định sai thì sẽ làm gì khác. Chưa cần thử những chi tiết không ảnh hưởng đến hướng đi.

### Bước 6: Thiết kế cách học và điều kiện ra quyết định

Chọn cách học phù hợp với câu hỏi: phỏng vấn để hiểu bối cảnh, quan sát để hiểu hành vi, thử quy trình để thấy tương tác, kiểm tra kỹ thuật để đánh giá khả thi. Không dùng một phương pháp trả lời mọi loại câu hỏi.

Ghi cách tuyển mẫu, dữ liệu cần thu, chỉ số chính, chỉ số bảo vệ, điều kiện dừng và giới hạn diễn giải. Giảm tối đa thông tin cá nhân phải thu.

### Bước 7: Giao trách nhiệm và hẹn điểm xem lại

Một người chịu trách nhiệm tổng hợp khung cơ hội. Mỗi giả định hoặc phụ thuộc có người theo dõi. Nhóm thống nhất ngày xem lại hoặc sự kiện kích hoạt xem lại, chẳng hạn có bằng chứng trái với giả định then chốt.

## 9. Mẫu khung cơ hội dùng trong công việc

Mẫu này có thể dùng làm ghi chú làm việc; không cần điền đầy mọi mục trước khi bắt đầu tìm hiểu.

```text
TÊN CƠ HỘI:
Phiên bản và ngày xem lại:
Người chịu trách nhiệm:

Người dùng trực tiếp / người mua / bên chịu tác động:
Hoàn cảnh và công việc:
Trở ngại, hệ quả và kết quả mong muốn:

Bằng chứng hiện có:
- Quan sát, nguồn, thời điểm, phạm vi mẫu:
- Điều chưa thể kết luận:

Ranh giới:
- Trong phạm vi:
- Ngoài phạm vi và lý do:
- Chưa rõ, người xác minh, hạn xem lại:

Giả định quan trọng:
- Phát biểu:
- Bằng chứng đang có:
- Nếu sai sẽ thay đổi quyết định nào:
- Cách kiểm chứng và dấu hiệu bác bỏ:

Ràng buộc đã xác nhận / nguồn xác nhận / thời hạn áp dụng:
Phụ thuộc / người sở hữu / phương án khi thiếu:

Điều kiện bắt đầu phép thử:
Chỉ số chính, cách tính và nguồn dữ liệu:
Chỉ số bảo vệ:
Điều kiện tiếp tục / điều chỉnh / dừng / chưa đủ thông tin:
Giới hạn của kết luận:

Quyết định hiện tại và bằng chứng dẫn đến quyết định:
Việc cần học tiếp / người phụ trách / thời điểm xem lại:
```

Khung tốt giúp người ngoài nhóm hiểu vì sao có quyết định, không chỉ biết nhóm đã chọn gì. Một câu ngắn có nguồn và giới hạn thường hữu ích hơn nhiều trang mô tả không thể kiểm chứng.

## 10. Cập nhật ranh giới mà không trượt phạm vi

Ranh giới là quyết định làm việc có thể sửa khi có bằng chứng mới. Không nên khóa cứng đến mức bỏ qua điều đã học, cũng không nên thêm mọi yêu cầu vào cùng một cơ hội.

Khi xuất hiện yêu cầu mới, thực hiện ba việc:

1. **Phân loại:** đây là tình huống thuộc cơ hội hiện tại, một biến thể cần nghiên cứu, hay cơ hội khác?
2. **Đánh giá ảnh hưởng:** nó thay đổi người dùng, kết quả, dữ liệu, rủi ro, phụ thuộc hoặc khả năng đo như thế nào?
3. **Ghi quyết định:** mở rộng ngay, hoãn lại, tách riêng hoặc giữ ngoài phạm vi; ghi lý do và bằng chứng.

Ví dụ, đề nghị “cho phép tìm người từ chi nhánh khác” không chỉ là thêm một bộ lọc. Nó có thể thay đổi người phê duyệt, quy tắc phân công, cách tính công và trách nhiệm vận hành. Nhóm cần đánh giá lại cơ hội thay vì âm thầm đưa vào phép thử hiện tại.

Nếu thay ranh giới giữa phép thử, ghi thời điểm đổi, lý do và các yêu cầu bị ảnh hưởng. Không gộp số liệu trước và sau như thể điều kiện hoàn toàn giống nhau. Khi phù hợp, báo cáo riêng từng nhóm hoặc bắt đầu lại phép đo.

Một nhật ký quyết định tối giản gồm: **ngày, thay đổi, bằng chứng, lý do, người chịu trách nhiệm và ảnh hưởng đến kết luận**.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây hại | Cách sửa |
|---|---|---|
| Ranh giới là một danh sách tính năng. | Nhóm khóa giải pháp trước khi hiểu vấn đề. | Viết phạm vi người dùng, công việc, hoàn cảnh và kết quả trước. |
| Phân khúc chỉ ghi “doanh nghiệp nhỏ”. | Không đủ rõ để tuyển người hoặc diễn giải khác biệt hành vi. | Thay bằng tiêu chí tuyển, chẳng hạn quản lý cửa hàng độc lập 10–20 nhân viên, đã chốt lịch tuần và có yêu cầu đổi ca trong cùng cửa hàng. |
| Dùng mong muốn được nói ra như bằng chứng sử dụng. | Ý định và hành vi có thể khác nhau. | Ghi “nói sẽ phản hồi” là tín hiệu quan tâm; kiểm tra nhật ký phản hồi thực tế và số lần cần nhắc riêng trước khi kết luận có thay đổi hành vi. |
| Mọi điều chưa biết đều bị gọi là ràng buộc. | Nhóm tự làm hẹp lựa chọn mà không có căn cứ. | Thay “bắt buộc tự động chọn người” bằng giả định cần thử; chỉ giữ giới hạn như “không tích hợp chấm công trong đợt này” khi có người xác nhận và thời hạn áp dụng. |
| Chỉ đo lợi ích cho người mua. | Có thể chuyển gánh nặng sang người sử dụng hoặc đội vận hành. | Bổ sung số lần nhân viên bị nhắc và phút hỗ trợ thủ công cạnh phút quản lý; rà soát phản ánh của cả ba nhóm trước khi mở rộng. |
| Đổi tiêu chí sau khi xem kết quả. | Dễ hợp thức hóa một ý tưởng không đạt kỳ vọng. | Chốt trước; nếu phải đổi, ghi lý do và báo cáo theo cả quy ước cũ lẫn mới khi có thể. |
| Chỉ đo trường hợp hoàn tất thành công. | Loại những trường hợp khó ra khỏi kết quả. | Xác định mẫu đủ điều kiện trước, giữ cả trường hợp bỏ dở và chưa giải quyết. |
| Đạt ngưỡng là lập tức triển khai rộng. | Bỏ qua chất lượng đo, chi phí, rủi ro và tính đại diện. | Gắn ngưỡng với một quyết định cụ thể, có xem xét giới hạn. |
| Không chỉ định người xử lý phụ thuộc. | Phép thử bị chặn dù kế hoạch đã được đồng ý. | Ghi rõ người sở hữu, thời điểm cần và phương án thay thế. |
| Ngoài phạm vi bị hiểu là không bao giờ làm. | Dễ tạo bất đồng không cần thiết với các bên liên quan. | Ghi “ngoài phạm vi lần này”, lý do và điều kiện xem lại. |

## Bài thực hành

Các dữ kiện mới dưới đây đều là tình huống học tập giả định. Mỗi bài có đầu vào riêng; không cộng gộp số liệu giữa các bài.

### Bài 1. Phân loại phát biểu trong khung cơ hội

Nhóm đang tìm hiểu đăng ký lớp tại một trung tâm. Sáu phát biểu đã được ghi như sau:

1. Nhật ký tuần trước tại trung tâm ghi 18 trong 40 phiếu đăng ký phải bổ sung thông tin.
2. Nhóm tin rằng người đăng ký sẽ điền đủ hơn nếu nhận hướng dẫn trước khi gửi; chưa thử hướng dẫn đó.
3. Người phụ trách trung tâm xác nhận đợt thử hai tuần này không được thu thông tin thẻ thanh toán.
4. Đội vận hành cần cấp mẫu phiếu đã ẩn danh trước thứ Hai để nhóm phân tích.
5. Lần thử chỉ áp dụng cho người trưởng thành tự đăng ký, không có người nộp hộ.
6. Nhóm chỉ xin thử bước tiếp nếu tỷ lệ phải bổ sung thông tin không quá 20% trong ít nhất 30 phiếu hợp lệ, không phát sinh sự cố dữ liệu.

**Đầu ra:** Bảng sáu dòng, mỗi dòng có loại phát biểu phù hợp nhất trong sáu loại ở mục 4, lý do và một việc cần kiểm tra hoặc ghi rõ thêm. Không suy 18/40 thành tỷ lệ của mọi trung tâm.

### Bài 2. Tính chỉ số và xử lý thiếu tình huống

Một thư viện thử quy trình gia hạn mượn sách. Đường cơ sở là 180 phút nhân viên xử lý chủ động trên 15 yêu cầu. Quy tắc thử đã chốt: cuối hai tuần cần ít nhất 20 yêu cầu đủ điều kiện, giảm ít nhất 25% phút chủ động/yêu cầu, không có gia hạn sai; chỉ xem xét thử rộng hơn khi các điều kiện đều đạt. Đợt thử ghi đủ 18 yêu cầu, tổng 162 phút, không có gia hạn sai được ghi nhận.

**Đầu ra:** Tính đường cơ sở, ngưỡng phút/yêu cầu, chỉ số thử và tỷ lệ giảm. Viết kết luận hai câu nêu quyết định hiện tại và dữ liệu cần bổ sung; phân biệt đạt mức số đo với đủ điều kiện chuyển bước.

### Bài 3. Xử lý chỉ số bảo vệ và trường hợp hủy

Nhóm thử xác nhận lịch tư vấn tại một điểm dịch vụ. Quy tắc ban đầu tính mọi yêu cầu đủ điều kiện đã gửi, kể cả hủy sau khi bắt đầu xử lý; mục tiêu không quá 5 phút chủ động/yêu cầu trên ít nhất 25 yêu cầu, chỉ số bảo vệ là không có hai xác nhận cuối cùng cho cùng một chỗ hẹn. Cuối đợt có 30 yêu cầu, tổng 120 phút, trong đó năm yêu cầu hủy sau khi bắt đầu xử lý; phát hiện hai chỗ hẹn đã gửi xác nhận cuối cùng cho hai người. Nhóm chưa đánh dấu được phút riêng của năm yêu cầu hủy.

**Đầu ra:** Tính chỉ số đúng theo quy ước; viết quyết định và ba bước xử lý ngay có người chịu trách nhiệm theo vai trò. Viết một tiêu chí Given–When–Then ngăn phản hồi trễ tạo xác nhận thứ hai. Giải thích vì sao không loại năm yêu cầu hủy để sửa kết quả.

### Bài 4. Tổng hợp phản hồi về đề nghị mở rộng phạm vi

Dùng tình huống cửa hàng trong mục 7. Một bên liên quan đề nghị:

> Thêm chức năng dự đoán nhân viên nào sẽ nghỉ và tự động đưa người thay từ mọi chi nhánh, vì như vậy mới tiết kiệm thời gian thật sự.

Hãy viết một phản hồi làm việc ngắn, có đủ:

1. Phần nào của đề nghị còn phù hợp với kết quả đang muốn cải thiện?
2. Hai thay đổi ranh giới đáng kể và một tác động của từng thay đổi.
3. Hai giả định mới cần kiểm chứng, không diễn đạt như dữ kiện.
4. Một phụ thuộc cần làm rõ trước khi thử.
5. Bước tiếp theo giúp học với mức cam kết thấp hơn xây toàn bộ đề nghị.

Không giả định rằng dữ liệu dự đoán, quyền sử dụng dữ liệu hoặc quyền điều chuyển nhân viên đã tồn tại.

**Đầu ra:** Phản hồi 150–220 từ đáp ứng năm ý trên, kèm một dòng nhật ký quyết định gồm thay đổi được đề nghị, quyết định hiện tại, người theo dõi và thời điểm xem lại.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Một cách phân loại chính như sau; một câu có thể chứa lớp phụ nhưng phải nêu rõ lớp đang dùng để ra quyết định.

| Câu | Loại và lý do | Việc cần ghi thêm hoặc kiểm tra |
|---|---|---|
| 1 | Dữ kiện: có số đếm, nguồn nhật ký và thời gian cụ thể. | Xác minh cách tính phiếu và phạm vi ghi nhận; không suy rộng sang nơi khác. |
| 2 | Giả định: dự báo hành vi khi có can thiệp chưa được thử. | Ghi quan sát có thể bác bỏ, chẳng hạn vẫn phải bổ sung nhiều dù đã nhận hướng dẫn. |
| 3 | Ràng buộc: giới hạn đợt thử do người có thẩm quyền xác nhận. | Ghi tên hoặc vai trò xác nhận, ngày quyết định và thời hạn hai tuần. |
| 4 | Phụ thuộc: đầu vào do đội khác phải cung cấp. | Giao người liên hệ và phương án nếu chưa có phiếu ẩn danh đúng hạn. |
| 5 | Điều kiện áp dụng: xác định nhóm mà phép thử có ý nghĩa. | Dùng tiêu chí này khi tuyển và gắn cùng giới hạn kết luận. |
| 6 | Điều kiện ra quyết định: nối ngưỡng, mức dữ liệu và bảo vệ với bước tiếp. | Làm rõ mẫu số phiếu hợp lệ, thời gian đo, cách phát hiện sự cố và người xem xét. |

**Bài 2.** Đường cơ sở = 180 / 15 = **12 phút/yêu cầu**; ngưỡng = 12 × 75% = **9 phút/yêu cầu**. Thử đạt 162 / 18 = **9 phút/yêu cầu**, giảm **25%**. Kết luận: “Số đo đạt mức giảm đã chọn nhưng chỉ có 18 yêu cầu, nên chưa đủ điều kiện xem xét thử rộng hơn. Cần thống nhất việc quan sát bổ sung để đạt ít nhất 20 yêu cầu, tiếp tục ghi đủ công sức, trường hợp chưa xong và sự cố, không sửa mẫu số để tuyên bố đạt.” Ngưỡng 20 là quy ước học tập của bài, không bảo đảm độ tin cậy thống kê.

**Bài 3.** Chỉ số đúng là 120 / 30 = **4 phút/yêu cầu**. Mặc dù đạt ngưỡng công sức và số lượng, hai chỗ hẹn bị xác nhận trùng vi phạm chỉ số bảo vệ nên phải tạm dừng luồng xác nhận bị lỗi, chưa mở rộng.

1. Người phụ trách vận hành kiểm tra với người có quyền chốt lịch, xác minh lịch đúng và thông báo lại cho các bên bị ảnh hưởng bằng quy trình đã được phép, tránh tiếp tục tạo xác nhận trùng.
2. Người phụ trách nghiên cứu giữ nguyên 30 yêu cầu trong nhật ký, đánh dấu năm yêu cầu hủy và hai chỗ hẹn sự cố, kiểm tra nguồn dữ liệu cùng thời gian xử lý; không bịa số phút còn thiếu.
3. Người phụ trách sản phẩm cùng vận hành xem lại cơ chế chốt một người, thử tình huống phản hồi đồng thời và phản hồi trễ trong môi trường không tác động lịch thật; chỉ xem xét chạy lại khi người chịu trách nhiệm đã xác minh cách xử lý và điều kiện bắt đầu.

Tiêu chí: **Given** chỗ hẹn đã có một xác nhận cuối cùng hợp lệ, **When** có người khác phản hồi đồng ý muộn, **Then** không tạo xác nhận cuối cùng thứ hai, hiển thị chỗ hẹn đã được nhận và ghi nhận phản hồi để truy vết. Năm yêu cầu hủy vẫn thuộc mẫu số vì quy tắc tính đã chốt như vậy; loại chúng hậu nghiệm gây thiên lệch. Chia 120 cho 25 còn làm sai cặp tử số–mẫu số vì 120 vẫn gồm công xử lý yêu cầu hủy.

**Bài 4.** Phản hồi mẫu:

“Cảm ơn đề nghị. Mục tiêu giảm công sức tìm người thay vẫn phù hợp, nhưng đề nghị này đổi hai ranh giới: từ trong một cửa hàng sang liên chi nhánh, làm thay đổi quyền phê duyệt; từ xử lý yêu cầu đã phát sinh sang dự đoán nghỉ, làm phát sinh nhu cầu dữ liệu và tác động tới nhân viên. Chúng ta chưa chứng minh có dữ liệu dự đoán hữu ích hơn cách đơn giản, cũng chưa biết nhân viên và quản lý có chấp nhận quy trình mới không. Cần làm rõ bên có quyền cho phép điều chuyển liên chi nhánh và giới hạn áp dụng trước khi thử. Tôi đề xuất giữ phép thử luồng phản hồi trong cùng cửa hàng để học giả định đang có; tách dự đoán và điều chuyển thành nhánh nghiên cứu riêng, chưa cam kết xây. Bước ít tốn kém hơn là lập bản đồ quy trình phê duyệt và tìm hiểu bối cảnh phát sinh nhu cầu liên chi nhánh, sau khi có quyền nghiên cứu phù hợp. Không dùng dữ liệu cá nhân hoặc thay đổi phân công thật khi chưa làm rõ quyền hạn và sự tham gia.”

Nhật ký: “Đề nghị dự đoán nghỉ và điều chuyển liên chi nhánh | giữ ngoài phạm vi CH-01, tách câu hỏi nghiên cứu | người phụ trách sản phẩm theo dõi | xem lại cuối đợt thử hai tuần hoặc khi có bằng chứng mới về nhu cầu và thẩm quyền.”

Các điểm tự đối chiếu cần giữ:

- **Kết quả vẫn liên quan:** giảm công sức tìm người thay. Tuy nhiên, đề nghị đã chọn một giải pháp trước khi chứng minh cơ chế hiện tại có tạo giá trị.
- **Thay đổi ranh giới thứ nhất:** từ một cửa hàng sang nhiều chi nhánh, kéo theo quyền phê duyệt và quy trình điều chuyển cần nghiên cứu lại.
- **Thay đổi ranh giới thứ hai:** từ phản ứng với yêu cầu đổi ca đã phát sinh sang dự đoán hành vi cá nhân, làm thay đổi dữ liệu cần thu, tác động đến người lao động và rủi ro của dự đoán sai.
- **Giả định mới:** có dữ liệu phù hợp để dự đoán tốt hơn một cách xử lý đơn giản; nhân viên và quản lý chấp nhận quy trình có gợi ý dựa trên dữ liệu đó. Cả hai đều chưa được chứng minh.
- **Phụ thuộc:** cần xác định ai có thẩm quyền cho phép quy trình liên chi nhánh và những giới hạn áp dụng; không mặc nhiên coi một quản lý có thể quyết định cho toàn hệ thống.
- **Bước tiếp:** giữ phép thử cơ chế phản hồi trong một cửa hàng để học giả định trọng yếu đang có; tách đề nghị mới thành nhánh nghiên cứu riêng nếu có căn cứ cho giá trị bổ sung. Trước khi xử lý dữ liệu cá nhân hoặc tác động đến phân công thật, cần làm rõ quyền hạn, sự tham gia và các rủi ro liên quan.

Có thể có lựa chọn khác hợp lý. Tiêu chí tự đánh giá là phản hồi có chỉ rõ ranh giới bị đổi, điều chưa biết và quyết định kế tiếp hay chỉ tranh luận rằng tính năng “hay” hoặc “khó”.

</details>

## Câu hỏi tự kiểm tra

1. Ranh giới cơ hội khác phạm vi tính năng của phiên bản đầu ở điểm nào?
2. Vì sao “ngoài phạm vi” và “chưa rõ” không nên dùng thay nhau?
3. Khi nào câu “phải dùng dữ liệu từ hệ thống hiện có” là ràng buộc, và khi nào chỉ là giả định hoặc lựa chọn giải pháp?
4. Vì sao một điều kiện cần đã được đáp ứng chưa phải bằng chứng đủ để đầu tư tiếp?
5. Điều gì có thể bị che khuất nếu chỉ đo phút chủ động/yêu cầu mà không xem kết quả bổ trợ?
6. Khi bằng chứng mới buộc đổi ranh giới giữa đợt thử, nhóm phải làm gì với số liệu và kết luận?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Ranh giới cơ hội** xác định ai, hoàn cảnh và kết quả đang được tìm hiểu; **phạm vi tính năng** xác định phần can thiệp định xây. Nhóm có thể thử nhiều giải pháp trong cùng cơ hội, nên không dùng danh sách màn hình thay cho mô tả vấn đề.
2. **Ngoài phạm vi** là quyết định có lý do chưa xử lý ở lần này; **chưa rõ** là thiếu thông tin để phân loại và cần người xác minh. Gộp hai vùng dễ loại một nhóm mà không có căn cứ hoặc đưa họ vào phép đo thiếu nhất quán.
3. Nó là **ràng buộc** khi có nguồn thẩm quyền và giới hạn áp dụng đã xác nhận. Nếu nhóm chỉ tin dữ liệu đó đủ hoặc tự chọn một cách triển khai thì phải ghi thành giả định hoặc lựa chọn để còn kiểm chứng; chữ “phải” không tự tạo căn cứ.
4. Quyền tuyển người hoặc có dữ liệu chỉ cho phép tiến hành phép thử; chúng chưa cho biết nhu cầu, hành vi hay giá trị kinh doanh. Mỗi quyết định đầu tư cần bằng chứng tương ứng với rủi ro và mức cam kết của bước đó.
5. Yêu cầu bị bỏ ngỏ có thể ít tốn phút nhưng không giúp người dùng; công việc cũng có thể chuyển sang nhân viên hoặc đội hỗ trợ. Vì thế cần đọc công sức cùng trạng thái hoàn tất, nhắc riêng, phản ánh và công vận hành, không chỉ chọn chỉ số đẹp.
6. Ghi thời điểm, lý do, người quyết định và trường hợp bị ảnh hưởng; kiểm tra lại tiêu chí tuyển, cách đo và điều kiện chuyển bước. Báo cáo tách trước–sau khi bối cảnh đã đổi, hoặc bắt đầu lại phép đo nếu không thể so sánh; không gộp rồi suy một kết luận chung.

</details>

## Checklist nghiệm thu

- [ ] Phát biểu cơ hội nêu người dùng, hoàn cảnh, trở ngại, hệ quả và kết quả mong muốn mà không bắt buộc một giải pháp.
- [ ] Mọi quan sát quan trọng có nguồn, thời điểm và phạm vi mẫu; phần chưa biết được ghi rõ, không trình bày như dữ kiện.
- [ ] Bảng ranh giới có trong phạm vi, ngoài phạm vi kèm lý do và chưa rõ kèm người xác minh cùng thời điểm xem lại.
- [ ] Nhóm người sử dụng, người mua và bên chịu tác động đều được xem xét, kể cả người có thể phải làm thêm việc.
- [ ] Giả định trọng yếu nêu được điều gì sẽ đổi nếu sai và quan sát nào khiến nhóm giảm niềm tin.
- [ ] Mỗi ràng buộc có nguồn xác nhận, thời hạn áp dụng; mỗi phụ thuộc có chủ sở hữu và phương án khi chưa đáp ứng.
- [ ] Điều kiện bắt đầu bao gồm quyền hạn, sự tham gia tự nguyện, dữ liệu tối thiểu và trách nhiệm xác nhận cuối cùng.
- [ ] Chỉ số chính có tử số, mẫu số, đơn vị, cửa sổ đo và quy tắc giữ cả trường hợp hủy, bỏ dở hoặc chưa giải quyết đủ điều kiện.
- [ ] Chỉ số bảo vệ có cách phát hiện, người xử lý và hành động tạm dừng; phản hồi trùng hoặc muộn không được tạo hai xác nhận cuối cùng.
- [ ] Ngưỡng được chốt trước, có nhánh chưa đủ thông tin và chỉ rõ bước nào được phép xem xét khi đạt, không mặc nhiên ra mắt rộng.
- [ ] Nhật ký quyết định ghi thay đổi ranh giới và tách dữ liệu không còn so sánh được; giới hạn suy rộng và công hỗ trợ thủ công đều được công bố.

## 11. Từ khung cơ hội sang quyết định sản phẩm

Một khung cơ hội rõ hỗ trợ các công việc tiếp theo:

- **Kiểm chứng giả thuyết:** chọn điều cần biết và bằng chứng có thể bác bỏ, thay vì thử một tính năng rồi tìm lý do giữ nó.
- **Định vị:** nói rõ ai được phục vụ trước, trong hoàn cảnh nào và nhận giá trị gì; không hứa cho những nhóm chưa được nghiên cứu.
- **Ưu tiên:** so sánh các cơ hội bằng giá trị kỳ vọng, chất lượng bằng chứng, rủi ro và chi phí học tiếp. Không ưu tiên chỉ vì phạm vi mô tả lớn hơn.
- **Lộ trình:** ghi bước học và điều kiện chuyển bước trước những cam kết đầu ra chưa chắc chắn.
- **Ra mắt:** chọn đúng nhóm được hỗ trợ và công bố giới hạn đã biết, tránh mở rộng lời hứa vượt khỏi điều đã kiểm chứng.
- **Theo dõi sau ra mắt:** xem các điều kiện ban đầu còn đúng không; khi nhóm người dùng hoặc hoàn cảnh đổi, có thể phải định hình lại cơ hội.

Trước khi chuyển bước, bạn cần trả lời được ba câu: **Cơ hội này áp dụng đến đâu? Điều gì phải đúng để nó có giá trị? Bằng chứng nào sẽ khiến chúng ta đi tiếp, sửa hướng hoặc dừng?** Nếu còn mơ hồ, việc cần làm tiếp thường là học cho rõ chứ chưa phải thêm tính năng vào lộ trình.

## Tài liệu tham khảo

Các nguồn dưới đây là hướng dẫn gốc để tra cứu phương pháp; phiếu CH-01 và các ngưỡng số trong bài là thiết kế minh họa, không phải tiêu chuẩn bắt buộc do các nguồn quy định.

1. [GOV.UK Service Manual — How the discovery phase works](https://www.gov.uk/service-manual/agile-delivery/how-the-discovery-phase-works). Tra cứu cách chuyển yêu cầu giải pháp thành vấn đề, xác định điều không thuộc phạm vi, tìm ràng buộc và quyết định có tiếp tục nghiên cứu hay không.
2. [Design Council — The Double Diamond](https://www.designcouncil.org.uk/resources/the-double-diamond/). Tra cứu mối liên hệ giữa khám phá bối cảnh và định nghĩa lại thách thức, trước khi phát triển và thử các giải pháp ở quy mô nhỏ.
3. [Strategyzer — How to test your idea: start with the most critical hypotheses](https://www.strategyzer.com/library/how-to-test-your-idea-start-with-the-most-critical-hypotheses). Tra cứu cách làm rõ giả định trọng yếu về mong muốn của khách hàng, khả thi và khả năng kinh doanh, rồi nối bằng chứng thử nghiệm trở lại giả thuyết ban đầu.
