# Bắt đầu từ vấn đề và kết quả cần đạt thay vì danh sách tính năng

> **Trọng tâm bài học:** Đi từ một đề nghị tính năng đến vấn đề có bằng chứng, kết quả đo được và quyết định thử giải pháp phù hợp. **Nguyên tắc cốt lõi:** Tính năng là phương tiện, nên chỉ coi việc phát hành là thành công khi kiểm tra được lợi ích cho người dùng cùng những tác dụng phụ cần tránh.

## Mục tiêu học tập

- Phân biệt đầu ra, kết quả và tác động trong một đề nghị sản phẩm cụ thể.
- Viết mô tả vấn đề có nhóm người dùng, hoàn cảnh, hậu quả và giới hạn bằng chứng.
- Thiết kế thước đo kết quả có tử số, mẫu số, điều kiện tính và chỉ số bảo vệ.
- So sánh ít nhất ba phương án giải quyết, gồm cả phương án không xây tính năng mới.
- Lập phép thử và tiêu chí quyết định tiếp tục, điều chỉnh hoặc dừng mà không kết luận vượt bằng chứng.

Một cuộc họp sản phẩm thường bắt đầu bằng những câu như “thêm bộ lọc”, “làm bảng điều khiển” hoặc “tích hợp AI”. Các đề xuất này có thể hữu ích, nhưng chưa cho biết ai đang gặp khó khăn, khó khăn xảy ra lúc nào, vì sao đáng giải quyết và điều gì phải thay đổi sau khi phát hành.

Trong quản lý sản phẩm, điểm xuất phát tốt hơn là một mối liên hệ có thể kiểm chứng: **một nhóm người dùng gặp vấn đề trong một hoàn cảnh cụ thể; nếu giải quyết được, họ sẽ đạt kết quả tốt hơn và sản phẩm sẽ tạo ra giá trị phù hợp với hướng kinh doanh**. Tính năng là một phương án để tạo ra thay đổi đó.

Bài học này thuộc chương Tư duy sản phẩm của module PRODUCT_MANAGEMENT. Trọng tâm là cách đi từ yêu cầu tính năng đến vấn đề, xác định kết quả cần đạt, rồi dùng bằng chứng để chọn và điều chỉnh giải pháp. Cách làm này tạo nền tảng cho kiểm chứng giả thuyết, định vị, ưu tiên, lập lộ trình, ra mắt và theo dõi sản phẩm.

## 1. Thay đổi điểm bắt đầu của cuộc thảo luận

### Hai cách diễn đạt cùng một yêu cầu

| Xuất phát từ tính năng | Xuất phát từ vấn đề và kết quả |
|---|---|
| “Quý này phải có chức năng xuất Excel.” | “Nhân viên cửa hàng đang mất nhiều thời gian đối chiếu đơn với khoản thanh toán. Cần giúp họ hoàn tất việc đối chiếu chính xác hơn và nhanh hơn.” |
| “Cần gửi thông báo nhắc người dùng quay lại.” | “Người đã bắt đầu một công việc quan trọng thường bỏ dở vì không biết bước tiếp theo. Cần giúp họ tiếp tục và hoàn thành công việc ấy.” |
| “Làm trang tổng quan cho quản lý.” | “Quản lý không phát hiện sớm các đơn cần xử lý, khiến phản hồi cho khách bị chậm. Cần giúp họ tìm và xử lý các trường hợp cần chú ý trong thời gian phù hợp.” |

Cột bên phải vẫn chưa chứng minh rằng vấn đề có thật hoặc giải pháp sẽ hiệu quả. Giá trị của cách diễn đạt này là làm lộ ra những điều cần tìm hiểu. Đội có thể hỏi về nhóm người dùng, quy trình hiện tại, mức độ ảnh hưởng và dấu hiệu thành công trước khi dành nhiều nguồn lực cho một phương án.

### Chuỗi suy luận cần giữ rõ

```mermaid
flowchart TD
    A["Định hướng sản phẩm và kinh doanh"] --> B["Nhóm người dùng, hoàn cảnh và vấn đề"]
    B --> C["Thu thập bằng chứng và ghi điều chưa chắc"]
    C --> D["Kết quả mong muốn, thước đo và chỉ số bảo vệ"]
    D --> E["So sánh các phương án giải quyết"]
    E --> F["Thử giả định rủi ro nhất trong phạm vi nhỏ"]
    F --> G["Đo kết quả và kiểm tra tác dụng phụ"]
    G --> H{"Bằng chứng đủ để quyết định?"}
    H -->|"Ủng hộ và an toàn"| I["Mở rộng thận trọng rồi tiếp tục đo"]
    H -->|"Chưa rõ vấn đề"| B
    H -->|"Giải pháp chưa hiệu quả"| E
    H -->|"Không đáng đầu tư hoặc gây hại"| J["Dừng hướng làm và lưu lý do"]
    I --> G
```

Đây là một vòng học hỏi, không phải dây chuyền chỉ đi một chiều. Khi thử giải pháp, đội có thể phát hiện mình chọn sai nhóm người dùng, hiểu sai nguyên nhân hoặc đặt sai thước đo. Quay lại sửa cách hiểu vấn đề là một phần của công việc sản phẩm, không phải dấu hiệu thất bại của quy trình.

## 2. Phân biệt đầu ra, kết quả và tác động

Ba khái niệm dễ bị trộn lẫn khi lập kế hoạch:

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Đầu ra (output)** | Đội đã tạo hoặc cung cấp cái gì? | Phát hành chức năng xuất tệp; bổ sung màn hình đối chiếu. |
| **Kết quả (outcome)** | Người dùng hoặc quy trình của họ đã thay đổi ra sao? | Người phụ trách tìm được các đơn chưa khớp thanh toán và xử lý đúng trong thời gian ngắn hơn. |
| **Tác động (impact)** | Thay đổi đó đóng góp gì cho mục tiêu rộng hơn? | Giảm chi phí vận hành; tăng giá trị sử dụng của sản phẩm; hỗ trợ duy trì khách hàng phù hợp. |

Một đầu ra có thể hoàn tất mà không tạo ra kết quả mong muốn. Chức năng xuất tệp có thể hoạt động đúng kỹ thuật nhưng người dùng vẫn phải sửa tên cột, tìm giao dịch trùng và đối chiếu thủ công như trước.

Ngược lại, một kết quả có thể đạt bằng nhiều đầu ra khác nhau. Giảm công sức đối chiếu có thể đến từ cách hiển thị trạng thái, quy tắc khớp giao dịch, hướng dẫn quy trình hoặc một tệp xuất có cấu trúc phù hợp. Không nên mặc định rằng phải xây phương án phức tạp nhất.

### Đừng coi chuỗi giá trị là quan hệ đã được chứng minh

```text
Màn hình đối chiếu rõ hơn
  → người dùng xử lý đơn chưa khớp nhanh hơn
  → cửa hàng tốn ít công vận hành hơn
  → khách hàng thấy sản phẩm đáng duy trì hơn
```

Mỗi mũi tên là một giả định cần bằng chứng. Cửa hàng có thể tiết kiệm thời gian nhưng vẫn rời sản phẩm vì giá, thiếu một năng lực cốt lõi khác hoặc ngừng kinh doanh. Đội nên theo dõi kết quả gần với thay đổi mình tạo ra, đồng thời quan sát tác động kinh doanh trong khoảng thời gian hợp lý. Không quy toàn bộ thay đổi doanh thu hay giữ chân cho một tính năng chỉ vì chúng xảy ra sau ngày phát hành.

Đầu ra vẫn cần được quản lý: phạm vi, chất lượng, thời hạn, tính tương thích và độ tin cậy đều quan trọng. Tư duy hướng kết quả bổ sung lý do và tiêu chuẩn thành công cho việc giao hàng, thay vì bỏ qua kỷ luật thực thi.

## 3. Viết vấn đề sao cho có thể tìm hiểu và hành động

Một mô tả vấn đề tốt giúp người đọc hình dung người dùng đang cố làm gì và mắc ở đâu. Có thể dùng khung sau:

> **[Nhóm người dùng]**, khi **[hoàn cảnh hoặc tác vụ]**, gặp **[khó khăn quan sát được]**, dẫn đến **[hậu quả đáng kể]**. Hiện họ xử lý bằng **[cách thay thế]**. Chúng ta biết điều này từ **[bằng chứng và giới hạn của bằng chứng]**.

Không bắt buộc nhồi mọi phần vào một câu dài. Có thể tách thành một đoạn vấn đề và vài dòng bằng chứng.

### Các thành phần cần làm rõ

- **Nhóm người dùng:** Vai trò, nhu cầu và đặc điểm quy trình có liên quan. “Mọi người dùng” thường quá rộng; “nhân viên trực tiếp chốt đơn tại cửa hàng trực tuyến có ít nhân sự” cho phép tìm đúng người để quan sát.
- **Hoàn cảnh:** Khi nào khó khăn xuất hiện? Trong tác vụ nào? Với loại dữ liệu hay điều kiện nào?
- **Khó khăn:** Người dùng không tìm thấy, không hiểu, không hoàn thành hoặc phải làm lại việc gì? Ưu tiên mô tả điều có thể quan sát.
- **Hậu quả:** Mất thời gian, sai quyết định, tăng rủi ro, bỏ lỡ việc cần làm hoặc phải trả thêm chi phí nào?
- **Cách thay thế:** Họ dùng bảng tính, nhắn tin, ghi chép hoặc nhờ người khác ra sao? Cách thay thế cho thấy công việc vẫn cần được hoàn tất dù sản phẩm chưa hỗ trợ tốt.
- **Bằng chứng:** Quan sát thực tế, dữ liệu hành vi và lời kể đang hỗ trợ phần nào? Điều gì vẫn chỉ là suy đoán?

### Ví dụ vấn đề còn yếu và cách sửa

**Còn yếu:** “Người dùng cần bộ lọc nâng cao để quản lý đơn tốt hơn.”

Câu này đã chọn phương án “bộ lọc nâng cao”, nhưng chưa nói được “tốt hơn” là gì.

**Cụ thể hơn:** “Khi chốt sổ cuối ngày, nhân viên cửa hàng có nhiều đơn chuyển khoản khó xác định đơn nào chưa khớp với khoản thu. Họ phải chuyển qua lại giữa danh sách đơn và bảng giao dịch, nên việc chốt sổ kéo dài và có nguy cơ bỏ sót trường hợp cần xử lý.”

Mô tả thứ hai mở ra nhiều phương án. Bộ lọc là một ứng viên, nhưng đội còn có thể xem xét cách gắn trạng thái, sắp xếp danh sách hoặc cải thiện dữ liệu tham chiếu.

### Phân biệt triệu chứng và nguyên nhân giả định

“Người dùng không hoàn tất bước thanh toán” là hiện tượng. “Họ không tin sản phẩm” là một cách giải thích có thể đúng hoặc sai. Những khả năng khác gồm lỗi thanh toán, phí xuất hiện muộn, thiếu phương thức phù hợp hoặc người dùng chỉ đang xem giá.

Ghi riêng hai phần:

```text
Quan sát: Có người rời luồng sau khi thấy tổng tiền.
Giả thuyết nguyên nhân: Chi phí bổ sung xuất hiện quá muộn.
Điều cần tìm hiểu: Họ hiểu tổng tiền ra sao, có gặp lỗi hay chỉ đang tham khảo?
```

Nếu mô tả vấn đề chứa một nguyên nhân chưa được kiểm chứng như sự thật, đội có thể tối ưu nhầm chỗ. Hỏi “vì sao” giúp mở rộng hiểu biết, nhưng không tự biến lời giải thích đầu tiên thành bằng chứng nhân quả.

## 4. Dùng bằng chứng để biết vấn đề có đáng giải quyết

Lời đề nghị của một khách hàng là một tín hiệu, không phải phép đo quy mô thị trường. Một điểm giảm trong biểu đồ cũng chưa nói được động cơ của người dùng. Cần ghép các nguồn bằng chứng theo câu hỏi đang cần trả lời.

| Câu hỏi | Bằng chứng phù hợp | Giới hạn cần nhớ |
|---|---|---|
| Người dùng thực sự làm công việc này thế nào? | Quan sát tác vụ, xem lại một lần thực hiện gần đây, mô tả quy trình và cách thay thế. | Một người có thể dùng quy trình rất riêng. |
| Khó khăn xuất hiện ở bước nào? | Dữ liệu sự kiện, thời gian tác vụ, lỗi, yêu cầu hỗ trợ được phân loại. | Dữ liệu có thể thiếu bước ngoài sản phẩm hoặc ghi nhận sai. |
| Vì sao khó khăn đó quan trọng? | Hỏi về hậu quả cụ thể, việc phải làm lại, quyết định bị chậm, chi phí phát sinh. | Câu trả lời chung chung hoặc giả định tương lai thường ít chắc chắn. |
| Vấn đề phổ biến đến đâu trong nhóm đích? | Mẫu nghiên cứu có chủ đích kết hợp dữ liệu trên tập người dùng đủ điều kiện. | Tỷ lệ trong mẫu thuận tiện không đại diện đương nhiên cho toàn bộ khách hàng. |
| Người dùng có đổi cách làm để giải quyết không? | Quan sát họ thử phương án, chuyển quy trình, dành thời gian hoặc chấp nhận một đánh đổi thật. | Đồng ý trong phỏng vấn chưa đồng nghĩa với sử dụng hay trả tiền. |

### Hỏi về hành vi gần đây

Thay vì hỏi “Anh/chị có thích tính năng tự động đối chiếu không?”, có thể hỏi:

- “Lần chốt sổ gần nhất diễn ra như thế nào?”
- “Đoạn nào mất nhiều thời gian nhất? Anh/chị có thể mô tả một trường hợp cụ thể không?”
- “Khi không xác định được khoản thu, anh/chị làm gì tiếp theo?”
- “Nếu không xử lý được ngay thì việc gì bị ảnh hưởng?”
- “Anh/chị đã thử cách nào khác? Vì sao cách đó chưa đủ?”

Các câu hỏi này không bảo đảm loại bỏ hoàn toàn thiên lệch. Chúng giúp đội tiếp cận trải nghiệm thực thay vì chỉ thu thập sự đồng tình với ý tưởng của mình.

### Giữ sổ bằng chứng ngắn gọn

Mỗi nhận định quan trọng nên có dấu vết về nguồn và mức độ chắc chắn:

| Nhận định | Loại bằng chứng | Trạng thái |
|---|---|---|
| Một số nhân viên phải đối chiếu ở ngoài sản phẩm. | Quan sát tác vụ và lời kể về lần sử dụng gần đây. | Có bằng chứng trong nhóm đã quan sát; chưa biết phạm vi rộng hơn. |
| Việc thiếu tham chiếu thanh toán là nguyên nhân chính. | Suy luận từ một vài trường hợp. | Giả thuyết cần kiểm tra thêm. |
| Tự động khớp giao dịch sẽ giảm sai sót. | Ý tưởng giải pháp của đội. | Chưa được kiểm chứng. |

Đừng dùng số lượng cuộc phỏng vấn như chứng chỉ cho một kết luận. Mức bằng chứng cần có phụ thuộc chi phí quyết định, độ đa dạng người dùng và rủi ro nếu hiểu sai. Một thử nghiệm nhỏ, dễ đảo ngược có thể tiến hành khi còn nhiều điều chưa biết; một thay đổi có khả năng gây mất dữ liệu cần sự thận trọng cao hơn.

## 5. Chuyển vấn đề thành kết quả cần đạt

Kết quả cần đạt mô tả thay đổi có ích, không chỉ mô tả sản phẩm mới có gì. Một phát biểu thực dụng thường gồm:

> Với **[nhóm và điều kiện áp dụng]**, cải thiện **[hành vi hoặc khả năng hoàn thành công việc]**, nhận biết bằng **[thước đo]**, từ **[mốc hiện tại]** đến **[mục tiêu dự kiến]** trong **[thời gian đánh giá]**, đồng thời không làm xấu đi **[chỉ số bảo vệ]**.

Nếu chưa có mốc hiện tại, hãy ghi rõ “chưa đo” và đặt việc đo mốc thành một bước học hỏi. Không tạo ra một con số chỉ để mục tiêu trông hoàn chỉnh.

### Ba lớp để chọn thước đo

1. **Thước đo kết quả chính:** Gần với lợi ích mà người dùng cần. Ví dụ: tỷ lệ ngày chốt sổ đúng trong thời gian mục tiêu.
2. **Thước đo giải thích hoặc hành vi trung gian:** Giúp hiểu vì sao kết quả thay đổi. Ví dụ: tỷ lệ trường hợp chưa khớp được phát hiện trước lúc chốt sổ, thời gian tìm một trường hợp cần xử lý, tỷ lệ sử dụng luồng mới.
3. **Chỉ số bảo vệ:** Phát hiện cái giá phải trả. Ví dụ: tỷ lệ khớp sai, số lần sửa kết quả đã xác nhận, lỗi truy cập hoặc công sức xử lý phát sinh ở bộ phận khác.

Số lượt mở màn hình hay số lần bấm nút có thể giúp hiểu mức sử dụng, nhưng không tự chứng minh công việc của người dùng đã tốt hơn. Số lần bấm giảm có thể do giao diện rõ hơn hoặc do người dùng bỏ cuộc. Luôn diễn giải cùng kết quả tác vụ và bối cảnh.

### Định nghĩa phép đo trước khi đọc kết quả

Một chỉ số có ích cần rõ ít nhất:

- Đơn vị quan sát là người, cửa hàng, phiên hay ngày hoạt động?
- Ai đủ điều kiện được tính? Trường hợp nào bị loại, và vì sao?
- Sự kiện bắt đầu và kết thúc tác vụ là gì?
- “Hoàn tất đúng” được xác nhận bằng cách nào?
- Khoảng thời gian và nguồn dữ liệu nào được dùng?
- Đếm lặp, dữ liệu thiếu hoặc thao tác ngoài sản phẩm được xử lý ra sao?

Ví dụ, “đối chiếu nhanh hơn” không đủ rõ. “Trung vị số phút từ lúc bắt đầu đối chiếu đến khi người phụ trách xác nhận hoàn tất cho một ngày hoạt động đủ điều kiện” cụ thể hơn. Nếu có nhiều trường hợp rất chậm, cần nhìn thêm phân bố hoặc phân vị cao, không chỉ một con số trung tâm.

### Mục tiêu là giả định điều hành, không phải lời tiên tri

Mức cải thiện mong muốn cần phù hợp giá trị cần tạo ra, mốc hiện tại, nguồn lực và thời gian học hỏi. Một mục tiêu tham vọng nhưng không dựa vào thực tế có thể khiến đội chỉ chọn người dùng dễ phục vụ hoặc đổi cách tính cho đẹp số.

Khi chưa chắc mức đích phù hợp, có thể đặt câu hỏi học hỏi trước: “Phương án này có giảm được công sức của nhóm đích mà không tăng khớp sai không?” Sau thử nghiệm, đội mới có thêm căn cứ cho mục tiêu triển khai rộng.

## 6. Tiếp nhận yêu cầu tính năng mà không phủ nhận người đề nghị

Người dùng, bán hàng, hỗ trợ và lãnh đạo thường diễn đạt nhu cầu bằng giải pháp vì đó là thứ dễ hình dung. Nhiệm vụ của người quản lý sản phẩm là tìm hiểu mục đích phía sau đề nghị, không phải chứng minh người đề nghị đang hỏi sai.

Một cuộc trao đổi có thể đi theo thứ tự:

1. **Ghi nhận nguyên văn đề nghị:** “Cần xuất danh sách đơn sang Excel.”
2. **Hỏi về công việc:** “Sau khi xuất, anh/chị làm gì với tệp?”
3. **Làm rõ hoàn cảnh và hậu quả:** “Việc này xảy ra lúc nào, với loại đơn nào? Nếu không xuất được thì phải làm thế nào?”
4. **Tóm tắt nhu cầu để đối chiếu:** “Có phải mục tiêu là tìm đơn chưa khớp thanh toán để chốt sổ, còn Excel là cách anh/chị đang dùng?”
5. **Làm rõ ràng buộc thật:** “Có bắt buộc phải dùng tệp này cho một hệ thống hoặc bên nhận cụ thể không?”
6. **Hẹn bước tiếp theo trong phạm vi đội có thể cam kết:** Tìm hiểu thêm, thử phương án hoặc phản hồi quyết định. Không hứa ngày phát hành khi đội chưa đánh giá.

Ràng buộc thật có thể làm thay đổi kết luận. Nếu bên kế toán cần một định dạng tệp xác định để nộp vào hệ thống hiện có, việc xuất tệp có thể là một phần bắt buộc của giải pháp. “Bắt đầu từ vấn đề” không có nghĩa loại bỏ mọi tính năng đã được đề xuất, mà là hiểu vì sao nó cần và giới hạn nào không thể bỏ qua.

## 7. So sánh nhiều phương án trước khi chốt phạm vi

Sau khi có vấn đề và kết quả mong muốn, hãy tạo vài phương án khác nhau về cơ chế tạo giá trị. Ba biến thể màu sắc của cùng một nút chưa phải ba hướng giải quyết khác nhau.

Ví dụ với việc đối chiếu đơn và khoản thu:

| Phương án | Cơ chế hỗ trợ kết quả | Giả định quan trọng | Đánh đổi cần xem xét |
|---|---|---|---|
| Hướng dẫn cách ghi tham chiếu thanh toán thống nhất. | Làm dữ liệu đầu vào dễ đối chiếu hơn. | Cửa hàng và người thanh toán có thể tuân theo quy ước. | Phụ thuộc hành vi bên ngoài sản phẩm. |
| Xuất tệp theo đúng trình tự đối chiếu hiện tại. | Giảm thao tác chuẩn bị bảng tính. | Chuẩn bị tệp là phần gây tốn công đáng kể. | Người dùng vẫn phải xử lý ngoài sản phẩm. |
| Danh sách đơn chưa khớp với thông tin cần kiểm tra. | Tập trung sự chú ý vào trường hợp cần xử lý. | Hệ thống xác định đúng trạng thái và cung cấp đủ ngữ cảnh. | Cần thiết kế trạng thái rõ và xử lý dữ liệu thiếu. |
| Gợi ý khớp giao dịch để người phụ trách xác nhận. | Giảm việc tìm kiếm và so sánh thủ công. | Dữ liệu đủ tốt để tạo gợi ý hữu ích. | Gợi ý sai có thể làm tăng công kiểm tra hoặc rủi ro. |

Ưu tiên có thể xét theo mức nghiêm trọng và tần suất của vấn đề, độ phù hợp chiến lược, giá trị kỳ vọng, độ chắc chắn của bằng chứng, công sức, phụ thuộc và rủi ro. Một bảng điểm chỉ hỗ trợ cuộc thảo luận; nó không biến các ước lượng yếu thành sự thật khách quan.

Cũng cần xem xét phương án không xây gì mới: sửa hướng dẫn, thay quy trình, cải thiện dữ liệu hoặc ngừng hỗ trợ một trường hợp không phù hợp định vị. Nếu không có phương án nào đủ giá trị so với chi phí, quyết định chưa triển khai có thể hợp lý. Nên lưu lý do và điều kiện khiến đội xem xét lại.

## 8. Kiểm chứng giả định trước khi đầu tư lớn

Một ý tưởng có thể thất bại vì nhiều lý do: vấn đề không đủ quan trọng, người dùng không hiểu cách dùng, công nghệ không đáp ứng, chi phí vận hành quá cao hoặc giải pháp trái với ràng buộc dữ liệu. Chọn phép thử theo điều chưa chắc và mức tổn thất nếu sai.

### Tách giả định để thử đúng câu hỏi

```text
Giả định về vấn đề:
  Đối chiếu là một trở ngại thường gặp và đáng kể với nhóm đích.

Giả định về giải pháp:
  Nếu các trường hợp chưa khớp được trình bày rõ,
  người phụ trách sẽ tìm và xử lý chúng nhanh hơn.

Giả định về khả năng thực hiện:
  Dữ liệu hiện có đủ để xác định trạng thái với độ tin cậy phù hợp.

Giả định về giá trị kinh doanh:
  Chi phí cung cấp và duy trì giải pháp tương xứng với giá trị tạo ra.
```

Phỏng vấn có thể giúp hiểu vấn đề nhưng không kiểm chứng đầy đủ độ chính xác của thuật toán khớp. Bản mẫu giao diện có thể kiểm tra khả năng hiểu và hoàn thành tác vụ, nhưng chưa chứng minh khả năng duy trì sử dụng nhiều tuần. Phép thử chỉ trả lời được câu hỏi nằm trong thiết kế của nó.

### Một thẻ thử nghiệm ngắn

| Thành phần | Nội dung cần ghi |
|---|---|
| Giả thuyết | Nếu làm gì cho ai trong hoàn cảnh nào, kết quả gì sẽ thay đổi và vì sao? |
| Điều chưa chắc nhất | Vấn đề, khả năng hiểu, dữ liệu, tính khả thi hay giá trị kinh doanh? |
| Phép thử | Quan sát tác vụ, thử bản mẫu, cung cấp dịch vụ thủ công có thông báo rõ hoặc thử nghiệm phạm vi nhỏ. |
| Thước đo và giới hạn | Đo kết quả nào, trên nhóm nào, thời gian nào; điều gì phép thử chưa thể kết luận? |
| Điều kiện quyết định | Khi nào tiếp tục, sửa hoặc dừng? Chỉ số bảo vệ nào buộc phải dừng? |
| Bước tiếp theo | Nếu kết quả ủng hộ, cần học hoặc triển khai điều gì nữa? |

Trong phép thử thủ công, không khiến người dùng tin hệ thống đã tự động hóa một năng lực mà thực tế đội đang làm thay. Với dữ liệu đơn hàng và thanh toán, chỉ dùng dữ liệu trong phạm vi cho phép, giới hạn người truy cập và không đưa thông tin nhạy cảm không cần thiết vào bản mẫu.

### Đọc kết quả trong phạm vi bằng chứng

So sánh trước và sau có thể bị ảnh hưởng bởi mùa vụ, khối lượng đơn, kinh nghiệm nhân viên hoặc thay đổi đồng thời ở quy trình. Nếu có điều kiện, dùng nhóm so sánh phù hợp và thiết kế phân nhóm để giảm sai lệch. Nếu chưa làm được, ghi rõ giới hạn và bổ sung bằng chứng từ quan sát tác vụ.

Một thử nghiệm nhỏ thuận lợi là lý do để học tiếp hoặc mở rộng thận trọng, không phải bảo đảm thành công cho mọi khách hàng. Khi kết quả không cải thiện, kiểm tra cả việc triển khai, khả năng đo và giả thuyết ban đầu trước khi quyết định chỉ bổ sung thêm tính năng.

## 9. Đưa tư duy hướng kết quả vào công việc hằng ngày

### Định vị và lựa chọn khách hàng

Không phải mọi vấn đề có thật đều thuộc phạm vi sản phẩm. Đội cần biết mình phục vụ ai, trong công việc nào và tạo khác biệt so với cách thay thế nào. Nếu sản phẩm tập trung cửa hàng nhỏ tự vận hành, một yêu cầu dành riêng cho tổ chức có quy trình kế toán phức tạp có thể không phù hợp dù khách hàng đề nghị rất quyết liệt.

Lựa chọn này cần được nói rõ. Nếu đội quyết định mở sang phân khúc mới, phải đánh giá lại nhu cầu, năng lực, chi phí phục vụ và định vị, thay vì coi đó là một tính năng nhỏ trong hàng đợi cũ.

### Lộ trình

Lộ trình có thể diễn đạt ở mức kết quả hoặc cơ hội:

> “Giúp cửa hàng chốt sổ cuối ngày ít tốn công hơn và không tăng sai sót; thử các cách hỗ trợ nhận diện đơn chưa khớp trước khi chốt giải pháp triển khai rộng.”

Khi bằng chứng đủ rõ, kế hoạch giao hàng vẫn cần đầu ra, phạm vi và mốc thời gian. Nên phân biệt cam kết đã chốt với phương án đang khảo sát. Tránh đổi tên một danh sách tính năng thành “lộ trình kết quả” trong khi mọi giải pháp và ngày phát hành vẫn được cố định trước khi tìm hiểu.

### Yêu cầu triển khai và tiêu chí nghiệm thu

Yêu cầu triển khai cần giữ dấu vết từ vấn đề đến lựa chọn giải pháp:

- Nhóm và hoàn cảnh được phục vụ.
- Bằng chứng và giả định còn mở.
- Kết quả cần tạo ra, chỉ số bảo vệ.
- Vì sao chọn phương án này thay cho phương án khác.
- Phạm vi, các trường hợp ngoại lệ và điều chưa làm.
- Cách ghi nhận dữ liệu để đánh giá sau phát hành.

Phân biệt **nghiệm thu đầu ra** và **đánh giá kết quả**. “Tệp xuất có đúng cột và không mất dữ liệu” có thể kiểm tra trước phát hành. “Nhân viên đối chiếu nhanh hơn trong công việc thực tế” cần quan sát sau khi dùng. Không dùng việc nghiệm thu kỹ thuật thành công để kết luận rằng kết quả người dùng đã đạt.

### Ra mắt và điều chỉnh

Trước ra mắt, xác định ai nên dùng trước, hướng dẫn nào cần có, cách hỗ trợ khi có lỗi, dấu hiệu dừng mở rộng và thời điểm đánh giá. Sau ra mắt, xem cả kết quả chính, chỉ số bảo vệ và phản hồi theo từng nhóm. Khi chưa đạt, cân nhắc sửa giải pháp, cải thiện khả năng tiếp cận, đổi nhóm đích hoặc dừng hướng làm; không mặc định cần tăng số lượng tính năng.

## 10. Ví dụ hoàn chỉnh: từ “xuất Excel” đến một quyết định sản phẩm

Toàn bộ dữ kiện và con số dưới đây là **tình huống minh họa giả định**, không phải số liệu thị trường hay kết quả nghiên cứu thực tế. Chúng dùng để thực hành chuỗi suy luận trong bài.

### Bối cảnh và yêu cầu ban đầu

Đội làm phần mềm quản lý đơn cho cửa hàng trực tuyến nhỏ nhận yêu cầu “thêm nút xuất Excel”. Đội chưa cam kết triển khai ngay. Khi tìm hiểu những lần chốt sổ gần đây, đội nhận thấy người phụ trách xuất đơn để so với bảng giao dịch, rồi đánh dấu các trường hợp chưa rõ. Một số người nói xuất tệp là việc họ muốn làm được; khó khăn sâu hơn là phải tìm thông tin ở nhiều nơi.

Đội ghi nhận vấn đề ở mức vừa đủ hẹp:

> Với cửa hàng nhỏ có đơn chuyển khoản cần đối chiếu cuối ngày, người phụ trách khó tìm các đơn chưa khớp với khoản thu, phải so sánh nhiều danh sách và có nguy cơ bỏ sót. Đội cần kiểm tra phần công sức nào đến từ việc chuẩn bị tệp và phần nào đến từ việc xác định trường hợp cần xử lý.

### Thiết lập mốc đo và mục tiêu thử nghiệm

Giả sử đội theo dõi được **40 ngày-cửa hàng đủ điều kiện** trong giai đoạn đo ban đầu. Một ngày-cửa hàng là một cửa hàng trong một ngày hoạt động; một cửa hàng xuất hiện nhiều ngày sẽ có nhiều đơn vị quan sát. Ngày đủ điều kiện là ngày có đơn chuyển khoản và người phụ trách thực hiện chốt sổ. Đội không coi 40 ngày-cửa hàng là 40 khách hàng độc lập.

Trong minh họa này:

- Có 18/40 ngày-cửa hàng chốt sổ trong tối đa 20 phút và không phát hiện sai lệch trong lần kiểm tra đối chiếu độc lập tiếp theo.
- Tỷ lệ kết quả chính ban đầu là `18 / 40 × 100% = 45%`.
- Đội đặt **mục tiêu thử nghiệm**, chưa phải cam kết, là đạt ít nhất 65% với định nghĩa và điều kiện đo giữ nguyên.
- Chỉ số bảo vệ là tỷ lệ cặp đơn-giao dịch bị xác nhận khớp sai trên tổng số cặp được kiểm tra. Mọi dấu hiệu khớp sai mới do giải pháp gây ra phải được xem xét trước khi mở rộng.
- Đồng thời ghi số ngày bị thiếu dữ liệu và lý do. Không lặng lẽ loại ngày khó để làm đẹp kết quả.

Thời gian “bắt đầu” là lúc người phụ trách mở quy trình đối chiếu cuối ngày; “kết thúc” là lúc họ xác nhận đã xử lý xong danh sách cần kiểm tra. Nếu họ quay ra bảng tính hoặc làm qua nhiều đợt, cần ghi cả khoảng công việc liên quan theo một quy tắc thống nhất. Khi công cụ chưa tự đo được phần ngoài sản phẩm, đội dùng nhật ký tác vụ có đối chiếu, đồng thời ghi rõ hạn chế của phép đo.

### Chọn điều cần học trước

Đội xem xét xuất tệp, danh sách đơn chưa khớp và gợi ý khớp tự động. Tự động hóa có rủi ro dữ liệu cao hơn, còn quan sát hiện tại chưa cho biết việc chuẩn bị tệp có phải nút thắt chính. Đội chọn thử một bản mẫu danh sách đơn cần kiểm tra với dữ liệu giả lập phản ánh các tình huống đã quan sát.

Giả thuyết giải pháp:

> Nếu người phụ trách thấy các trường hợp chưa khớp cùng thông tin cần so sánh ở một nơi, họ sẽ xác định việc cần xử lý nhanh hơn mà không tăng quyết định khớp sai.

Bản mẫu có thể kiểm tra người dùng có hiểu trạng thái và tìm đúng trường hợp hay không. Nó chưa đo được tỷ lệ ngày chốt sổ thành công trong môi trường thật, cũng chưa xác nhận chất lượng dữ liệu tích hợp. Nếu thử bản mẫu cho thấy cơ chế này có triển vọng, đội cần thử phạm vi nhỏ trong vận hành thật trước khi kết luận về kết quả chính.

### Đọc kết quả minh họa

Giả sử sau một đợt thử vận hành, đội quan sát được 28/40 ngày-cửa hàng đáp ứng điều kiện thành công, tương đương 70%. Mức tăng từ 45% lên 70% là **25 điểm phần trăm**. Nếu biểu diễn mức tăng tương đối thì là `(70% − 45%) / 45% ≈ 55,6%`; hai cách diễn đạt này khác nhau.

Con số 70% vượt mục tiêu thử nghiệm 65%, nhưng chưa đủ để tuyên bố giải pháp đã được chứng minh trên toàn bộ khách hàng. Đội còn cần kiểm tra:

- Các ngày-cửa hàng ở hai giai đoạn có khối lượng và độ phức tạp đơn tương đương không?
- Có thay đổi quy trình hoặc hỗ trợ thủ công đi kèm không?
- Một vài cửa hàng có chi phối phần lớn số quan sát không?
- Chỉ số bảo vệ có thay đổi không? Cách kiểm tra sai lệch có được giữ như cũ không?
- Người dùng có tiếp tục đạt kết quả khi không còn được hướng dẫn sát không?

Nếu chưa có nhóm so sánh hoặc thiết kế loại trừ được các nguyên nhân khác, kết luận phù hợp là: “Kết quả quan sát ban đầu ủng hộ việc tiếp tục thử ở phạm vi lớn hơn; chưa đủ để quy toàn bộ mức cải thiện cho giải pháp.”

Quyết định cuối cùng có thể vẫn bao gồm xuất Excel, nếu dữ liệu cho thấy người dùng còn cần bàn giao cho kế toán. Điểm khác biệt là đội hiểu vai trò của đầu ra đó trong công việc, biết khi nào nó đủ và biết đo lợi ích tạo ra.

### Sản phẩm bàn giao: bản quyết định và điều kiện nghiệm thu

Bản dưới đây chốt lại toàn bộ ví dụ thành một đầu ra mà thiết kế, kỹ thuật và vận hành có thể cùng rà soát. Phần “kế hoạch tiếp theo” là lựa chọn minh họa cho đợt thử mới, không phải dữ liệu đã thu thập thêm.

| Trường quyết định | Nội dung đã điền |
|---|---|
| Người dùng và vấn đề | Người phụ trách chốt sổ ở cửa hàng trực tuyến nhỏ có đơn chuyển khoản phải tìm đơn và khoản thu ở nhiều nơi, làm tăng công sức và nguy cơ bỏ sót. |
| Bằng chứng và giới hạn | Trong tình huống giả định: mốc đầu 18/40 ngày-cửa hàng thành công, đợt thử 28/40. Các quan sát lặp theo cửa hàng, chưa có nhóm so sánh và chưa cung cấp kết quả kiểm tra chỉ số bảo vệ; không suy ra quan hệ nhân quả hay sự an toàn. |
| Kết quả cần đạt | Tăng tỷ lệ ngày-cửa hàng chốt sổ trong tối đa 20 phút, không có sai lệch phát hiện ở lần đối chiếu độc lập tiếp theo; mục tiêu thử nghiệm ít nhất 65%. |
| Phương án được chọn để học tiếp | Danh sách đơn cần kiểm tra, có thông tin tham chiếu và trạng thái dữ liệu; người phụ trách xác nhận, không tự động ghi nhận khớp. |
| Phương án chưa chọn | Hướng dẫn tham chiếu có thể giảm lỗi đầu vào nhưng phụ thuộc hành vi; xuất tệp vẫn cần xét nếu phải bàn giao; tự động khớp chưa phù hợp khi rủi ro dữ liệu còn mở. |
| Phạm vi và việc không làm | Chỉ hỗ trợ nhận diện, đối chiếu và xác nhận trong phạm vi quyền hiện có. Không thay thế kế toán, không tự sửa giao dịch và không xóa đường xuất tệp đang phục vụ bàn giao. |
| Quy tắc đo | Mẫu số là toàn bộ ngày-cửa hàng đủ điều kiện đã đăng ký theo dõi trong cửa sổ đo; tử số chỉ gồm ngày có đủ bằng chứng hoàn tất đúng trong 20 phút. Ngày thiếu nhật ký hoặc chưa có kiểm tra độc lập giữ trong mẫu số nhưng chưa tính thành công, đồng thời báo riêng số thiếu và nguyên nhân. Mỗi cửa hàng-ngày chỉ đếm một lần. |
| Bảo vệ | Kiểm tra độc lập toàn bộ cặp được xác nhận trong đợt thử để tính số cặp khớp sai/tổng cặp được kiểm tra; báo cả số lượng và tỷ lệ. Dấu hiệu lỗi mới nghi do giải pháp gây ra phải dừng mở rộng để điều tra; thiếu dữ liệu kiểm tra không được hiểu là không có lỗi. |
| Kế hoạch tiếp theo và trách nhiệm | PM chịu trách nhiệm quyết định sau hai tuần thử tiếp theo; vận hành đối chiếu nhật ký hằng ngày và kiểm tra độc lập vào ngày làm việc kế tiếp. Trước khi mời thêm cửa hàng, phải xác minh chỉ số bảo vệ của đợt trước và quyền truy cập; thiết kế/kỹ thuật xử lý các trạng thái bên dưới. |
| Quy tắc kết thúc đợt thử | Chỉ cân nhắc mở thêm một nhóm tương đồng khi đạt mục tiêu 65%, dữ liệu kiểm tra đầy đủ và không có lỗi mới do giải pháp chưa được xử lý. Dưới mục tiêu thì xem lại cơ chế và vấn đề; thiếu bằng chứng thì chưa mở rộng, không đổi mẫu số để đạt đích. |

Các tiêu chí sau là **nghiệm thu đầu ra**, không thay thế phép đo kết quả trong vận hành:

| Mã | Given — Bối cảnh | When — Hành động | Then — Điều kiện đạt |
|---|---|---|---|
| AC1 | Đơn và một khoản thu có đủ tham chiếu để người phụ trách đối chiếu; dữ liệu đã cập nhật. | Người có quyền mở chi tiết rồi xác nhận cặp. | Thông tin hai phía được hiển thị, chỉ đổi trạng thái sau xác nhận; lưu ai xác nhận, lúc nào và cặp nào để kiểm tra lại. |
| AC2 | Có hai khoản thu cùng số tiền, không có tham chiếu phân biệt. | Người phụ trách mở đơn cần đối chiếu. | Hiển thị “cần kiểm tra” và các ứng viên, không tự chọn cặp hay đánh dấu đã khớp; cho phép quay lại sau khi xác minh. |
| AC3 | Tệp giao dịch chưa được tải hoặc nguồn đang cập nhật lỗi. | Người phụ trách xem danh sách cuối ngày. | Hiển thị “chưa đủ dữ liệu” cùng thời điểm cập nhật gần nhất; không kết luận đơn chưa thanh toán từ sự vắng mặt của giao dịch. |
| AC4 | Cửa hàng cần tệp để chuyển cho kế toán. | Người phụ trách chọn bàn giao dữ liệu. | Giữ đường bàn giao hiện có; xác minh định dạng bên nhận trước khi thay đổi, không ép dùng danh sách mới thay cho nghĩa vụ bàn giao. |
| AC5 | Kiểm tra độc lập phát hiện một cặp khớp sai có thể liên quan luồng mới. | Vận hành ghi nhận sự cố. | Dừng mở rộng, giữ dấu vết để điều tra và cho người có trách nhiệm dùng quy trình đối chiếu cũ; không xóa xác nhận để làm đẹp chỉ số. |

### Phân tích thiết kế và nhánh ngoại lệ

1. **Chọn danh sách cần xử lý thay vì tự động khớp:** Cơ chế nhắm vào công tìm kiếm đang quan sát được, trong khi vẫn giữ người xác nhận ở quyết định có rủi ro. Đây là giả thuyết cần thử, không phải khẳng định danh sách chắc chắn tốt hơn xuất tệp.
2. **Tách trạng thái thiếu dữ liệu khỏi chưa khớp:** Không nhìn thấy giao dịch chưa chứng minh khách chưa trả tiền. AC2 và AC3 giữ sự chưa chắc hiển thị được, tránh tạo quyết định tài chính sai từ một khoảng trống dữ liệu.
3. **Đo hoàn thành đúng thay vì lượt mở màn hình:** Việc nhiều người dùng danh sách chỉ cho biết mức tiếp cận. Ghép thời gian với đối chiếu độc lập giúp phát hiện phương án nhanh hơn nhưng sai hơn.
4. **Giữ điều kiện bàn giao và đường quay lại:** Một phân khúc có thể thật sự cần xuất tệp; AC4 tránh đánh mất ràng buộc đó. AC5 bảo đảm đội có hành động cụ thể khi chỉ số bảo vệ báo động, thay vì chỉ ghi nhận một con số xấu.

Nhánh biên đi trọn luồng: khi hai giao dịch trùng tiền lại thiếu tham chiếu, người dùng thấy “cần kiểm tra”, xác minh ngoài luồng với người có trách nhiệm và chỉ xác nhận khi có căn cứ. Nếu hết ngày vẫn chưa rõ, giữ trạng thái chưa xử lý và không tính ngày đó thành công; không ép khớp để đạt mục tiêu 65%. Bằng chứng này có thể khiến đội quay lại cải thiện chất lượng tham chiếu trước khi mở rộng giải pháp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi tên tính năng thành vấn đề: “Người dùng không có bảng điều khiển.” | Không nói được công việc hay hậu quả; giải pháp đã bị khóa sẵn. | Hỏi quyết định nào đang bị chậm, thiếu thông tin gì và đang xử lý ra sao. Viết lại thành “người chốt sổ khó tìm đơn chưa khớp nên phải so nhiều danh sách”, rồi ghi bằng chứng cần kiểm tra. |
| Lấy người đề nghị lớn tiếng nhất làm đại diện. | Có thể ưu tiên trường hợp hiếm hoặc lệch định vị. | Gắn đề nghị với phân khúc và tác vụ; đối chiếu nhật ký hỗ trợ cùng quan sát ở các quy trình khác. Ghi rõ chưa biết mức phổ biến thay vì coi một khách hàng là toàn thị trường. |
| Viết mục tiêu “tăng tương tác”. | Tương tác tăng có thể do người dùng phải thao tác nhiều hơn. | Thay bằng kết quả tác vụ, như tỷ lệ chốt sổ đúng trong 20 phút; bổ sung tỷ lệ khớp sai làm bảo vệ. Lượt mở màn hình chỉ dùng giải thích mức tiếp cận. |
| Chỉ theo dõi tỷ lệ dùng tính năng. | Sử dụng chưa đồng nghĩa với kết quả tốt. | Đo thêm thành công tác vụ, chất lượng và công sức thực tế trên nhóm đủ điều kiện. Nếu lượt dùng tăng mà hoàn thành đúng giảm, điều tra lỗi và cách hiểu trạng thái trước khi mở rộng. |
| Chọn giải pháp trước, rồi chỉ tìm bằng chứng ủng hộ. | Bỏ qua dấu hiệu bác bỏ và phương án đơn giản hơn. | Trước phép thử, ghi giả thuyết cạnh tranh và điều kiện đổi ý: nếu người dùng vẫn tìm sai đơn dù hiểu giao diện, kiểm tra chất lượng tham chiếu thay vì chỉ thêm bộ lọc. So sánh cả phương án sửa quy trình. |
| Đặt kết quả quá xa khả năng tác động của đội. | Khó học được điều gì từ một thay đổi nhỏ. | Đo công việc gần với thay đổi: thời gian tìm đúng đơn và tỷ lệ xử lý đúng. Giữ “tăng giữ chân nhờ giảm công vận hành” ở dạng giả thuyết cần theo dõi thêm, không lấy doanh thu tăng làm bằng chứng duy nhất. |
| Nghiên cứu mãi để tránh quyết định. | Học thêm không tương xứng với thời gian và cơ hội bị mất. | Chọn câu hỏi rủi ro nhất và phép thử nhỏ; ghi ai quyết định ở mốc nào. Ví dụ kết thúc đợt hai tuần phải chốt học tiếp, sửa hay dừng, kèm lý do thay vì mở thêm phỏng vấn không có câu hỏi mới. |
| Dùng kết quả tốt của một nhóm để mở rộng cho tất cả. | Khác biệt về quy trình, dữ liệu hoặc năng lực có thể làm giải pháp thất bại. | Ghi điều kiện áp dụng và mở từng nhóm tương đồng; kiểm tra riêng cửa hàng cần tệp bàn giao hoặc có dữ liệu thiếu. Dừng mở rộng nếu chỉ số bảo vệ xấu đi, dù nhóm đầu đạt mục tiêu. |

Một ngoại lệ quan trọng là công việc bắt buộc: sửa lỗi nghiêm trọng, đáp ứng nghĩa vụ đã xác định hoặc duy trì tính tương thích. Đội có thể phải thực hiện một đầu ra cụ thể ngay, không cần tạo cuộc thi ý tưởng để chứng minh lại điều bắt buộc. Tuy vậy, vẫn cần hiểu ai bị ảnh hưởng, rủi ro nào được giảm, tiêu chí hoàn thành và cách xác nhận thay đổi không gây hại. Với yêu cầu liên quan quy định hay hợp đồng, xác minh ràng buộc thực tế với người có trách nhiệm thay vì dựa vào suy đoán của đội sản phẩm.

## 11. Áp dụng vào một yêu cầu đang có

Chọn một đề nghị tính năng trong công việc hoặc dùng tình huống giả định của riêng bạn. Đừng bắt đầu bằng việc thiết kế màn hình. Hoàn thành bản ghi ngắn sau:

```text
Đề nghị ban đầu:
Nhóm người dùng và hoàn cảnh:
Công việc họ muốn hoàn tất:
Khó khăn và hậu quả hiện tại:
Cách thay thế họ đang dùng:

Bằng chứng đã có, phạm vi và giới hạn:
Điều mới chỉ là giả định:

Kết quả cần thay đổi:
Thước đo chính, đơn vị và điều kiện tính:
Mốc hiện tại hoặc cách sẽ đo mốc:
Mục tiêu dự kiến và thời gian đánh giá:
Chỉ số bảo vệ:

Các phương án khác nhau về cơ chế giải quyết:
Giả định rủi ro nhất:
Phép thử nhỏ nhất có thể trả lời giả định đó:
Điều kiện tiếp tục, điều chỉnh hoặc dừng:
```

Để tự đối chiếu, hãy kiểm tra xem một người khác có thể trả lời các câu hỏi sau chỉ từ bản ghi của bạn hay không:

- Họ có hình dung được một lần cụ thể mà người dùng gặp khó khăn không?
- Vấn đề có còn ý nghĩa nếu bỏ tên tính năng khỏi mô tả không?
- Có phân biệt lời kể, hành vi quan sát và suy luận của đội không?
- Có thể đạt kết quả bằng hơn một phương án không?
- Nếu tính năng được dùng nhiều nhưng công việc không tốt hơn, cách đo có phát hiện được không?
- Có nêu được điều gì sẽ khiến đội đổi ý hoặc chưa mở rộng không?

Nếu chưa trả lời được, hãy sửa chỗ thiếu thông tin hoặc ghi rõ câu hỏi cần tìm hiểu. Đừng lấp khoảng trống bằng một con số hoặc một giải pháp chắc chắn giả tạo.

## Bài thực hành

Các dữ kiện sau đều là giả định để tự giải. Bốn bài là các tình huống **độc lập**, không cộng dồn mẫu hay dùng kết quả của ví dụ xuyên suốt làm bằng chứng cho chúng.

### Bài 1. Viết lại đề nghị mà chưa chốt giải pháp

**Đầu vào:** Đội cung cấp dịch vụ đăng ký trực tuyến nhận đề nghị “gửi thông báo để người dùng quay lại”. Trong sáu người đã bắt đầu hồ sơ được chọn để quan sát, bốn người mất hơn ba phút tìm lại bước đang làm dở; hai người còn lại quay lại đúng bước nhưng gặp lỗi tải tài liệu. Chưa biết mức độ phổ biến trong toàn bộ người dùng và chưa thử thông báo.

**Đầu ra cần nộp:** Viết mô tả vấn đề cho một trong hai nhóm; nêu hai điều đã quan sát và hai giả thuyết còn cần kiểm chứng. Phân loại “gửi thông báo” là đầu ra hay kết quả, rồi viết một kết quả cần đạt không khóa sẵn phương án.

### Bài 2. Tính kết quả khi dữ liệu thiếu và có tác dụng phụ

**Đầu vào:** Một công cụ xử lý yêu cầu hỗ trợ định nghĩa thành công là một phiên hoàn tất đúng trong tối đa mười phút. Giai đoạn trước có 28/50 phiên đủ điều kiện thành công, dữ liệu đầy đủ. Giai đoạn sau có 50 phiên đủ điều kiện: 36 thành công đã xác minh, 10 không đạt, bốn chưa có kết quả xác minh. Quy tắc đã chốt là giữ phiên thiếu xác minh trong mẫu số nhưng chưa tính thành công. Chỉ số bảo vệ là số quyết định sai/tổng quyết định được kiểm tra: trước `1/160`, sau `3/150`. Mục tiêu kết quả chính là ít nhất 70%; điều kiện mở rộng còn yêu cầu chỉ số bảo vệ không xấu đi. Không có nhóm so sánh.

**Đầu ra cần nộp:** Tính tỷ lệ chính hai giai đoạn, chênh lệch điểm phần trăm và tăng tương đối. Báo riêng dữ liệu thiếu; tính chỉ số bảo vệ; quyết định có mở rộng ngay không và nêu giới hạn kết luận. Giải thích vì sao không được công bố `36/46` như tỷ lệ chính đã định nghĩa.

### Bài 3. Xử lý yêu cầu có ràng buộc thật

**Đầu vào:** Mười cửa hàng cùng yêu cầu “trang tổng quan”. Sáu cửa hàng phải bàn giao tệp cho hệ thống của bên kế toán vào thứ Sáu; bên nhận đã xác nhận chỉ nhập CSV UTF-8 với các cột `order_id`, `amount`, `paid_at`. Bốn cửa hàng còn lại không có yêu cầu tệp, nhưng người chốt sổ khó tìm đơn chưa rõ thanh toán. Chưa có số đo thời gian hay tỷ lệ sai; một cửa hàng trong nhóm cần CSV vẫn thiếu đặc tả định dạng ngày của `paid_at`.

**Đầu ra cần nộp:** Lập bảng quyết định theo hai nhóm và thêm một nhánh thiếu đặc tả. Đề xuất hai cơ chế giải quyết khác nhau cho nhóm khó tìm đơn; nêu phép thử và kết quả cần đo cho mỗi cơ chế. Chỉ ra điều đội phải làm rõ trước khi chốt phạm vi bàn giao, không tự điền định dạng ngày hay hứa ngày phát hành.

### Bài 4. Thiết kế bản quyết định từ vấn đề đến phép thử

**Đầu vào:** Công cụ phê duyệt nội bộ nhận đề nghị “thêm bảng điều khiển”. Trong hai tuần đo mốc có 50 yêu cầu hợp lệ, mỗi yêu cầu có một mã duy nhất; 30 yêu cầu được duyệt trong 48 giờ và không phải trả lại để bổ sung. Trong mười tác vụ được quan sát riêng, sáu lần người gửi chọn nhầm người duyệt và bốn lần thiếu tài liệu; mẫu quan sát này không đại diện đương nhiên cho 50 yêu cầu. Đội có hai tuần thử, mục tiêu thử nghiệm ít nhất 75% hoàn tất đúng trong 48 giờ. Không được mở rộng quyền xem tài liệu; mọi truy cập trái quyền phải dừng phép thử để xử lý. Chưa có dữ liệu sau can thiệp.

**Đầu ra cần nộp:** Viết bản quyết định ngắn có nhóm, vấn đề, bằng chứng và giới hạn; so sánh ba phương án, gồm một phương án không xây mới. Chọn một giả định rủi ro và phép thử trả lời được nó; định nghĩa tử số, mẫu số, cửa sổ đo, dữ liệu thiếu và chỉ số bảo vệ. Viết ba tiêu chí Given–When–Then, trong đó có thiếu tài liệu và truy cập trái quyền; đặt điều kiện tiếp tục, điều chỉnh hoặc dừng. Không bịa kết quả sau thử nghiệm.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Có thể chọn nhóm tìm lại hồ sơ: “Người đã bắt đầu hồ sơ, khi quay lại để tiếp tục, khó xác định bước còn dở, làm tăng công tìm kiếm trước khi tiếp tục đăng ký. Trong nhóm được quan sát có bốn trường hợp mất hơn ba phút; chưa xác định ảnh hưởng đến tỷ lệ hoàn tất trên toàn bộ người dùng.” Hai quan sát là bốn người tìm lâu và hai người quay lại đúng bước nhưng tải tài liệu lỗi. Hai giả thuyết là vị trí tiếp tục chưa rõ khiến tìm kiếm kéo dài, và việc tìm được đúng bước sớm hơn có thể tăng khả năng hoàn tất. Chúng cần thử chứ không được gắn nhãn nguyên nhân đã chứng minh. Gửi thông báo là đầu ra; kết quả có thể là tăng tỷ lệ người quay lại tìm đúng bước và tiếp tục thành công, đồng thời không tăng lỗi hay liên hệ không mong muốn. Cần đo mốc trước khi đặt mức tăng. Không gom lỗi tải tài liệu thành “quên quay lại” vì dữ kiện đã cho thấy cơ chế khác nhau.

**Bài 2.** Tỷ lệ trước là `28/50 = 56%`, sau là `36/50 = 72%`; tăng `16 điểm phần trăm`, tương đối `16/56 × 100% ≈ 28,6%`. Bốn phiên thiếu xác minh chiếm `4/50 = 8%`, phải báo cùng kết quả chính; chưa gọi cả bốn là thất bại đã xác nhận. Chỉ số bảo vệ trước là `1/160 = 0,625%`, sau là `3/150 = 2%`, xấu đi `1,375 điểm phần trăm`. Chưa mở rộng vì vi phạm điều kiện bảo vệ, dù tỷ lệ chính vượt 70%; cần điều tra quyết định sai và hoàn thiện xác minh. `36/46 ≈ 78,3%` chỉ là tỷ lệ trên các phiên đã biết kết quả, có thể báo bổ sung với nhãn rõ, không thay cho chỉ số đã chốt vì đã loại các phiên thiếu. So sánh trước–sau chưa quy được mức tăng cho công cụ; khối lượng, độ khó và thành phần phiên có thể khác nhau.

**Bài 3.** Bảng quyết định gợi ý:

| Điều kiện | Hướng xử lý | Điều kiện nghiệm thu hoặc học tiếp |
|---|---|---|
| Thuộc nhóm cần bàn giao, đặc tả đã đủ. | Giữ khả năng xuất CSV đúng hợp đồng dữ liệu, xác minh cả đơn vị tiền và múi giờ nếu bên nhận chưa nêu. | Tệp UTF-8 có đúng ba cột đã xác nhận và được bên nhận nhập thử thành công bằng dữ liệu giả lập phù hợp; không coi việc nhập thành công là đã giảm công chốt sổ. |
| Thuộc nhóm cần bàn giao nhưng thiếu định dạng `paid_at`. | Ghi câu hỏi còn mở, xác minh với bên nhận theo quy trình được phép; chưa chốt khả năng tương thích. | Có định dạng ngày và ví dụ hợp lệ do bên nhận xác nhận trước khi nghiệm thu nhánh đó; không tự chọn chuẩn ngày. |
| Thuộc nhóm khó tìm đơn và không cần bàn giao tệp. | So sánh danh sách đơn cần kiểm tra với phiếu đối chiếu thủ công theo mã đơn và tham chiếu khoản thu. | Bản mẫu danh sách kiểm tra khả năng tìm đúng đơn; phiếu đối chiếu được thử bằng tác vụ tương đương để đo công tìm kiếm mà không xây tính năng mới. |

Hai cơ chế cho nhóm cuối khác nhau ở chỗ sản phẩm tập trung thông tin sẵn so với thay đổi cách dùng năng lực hiện có. Với mỗi cơ chế, đo thời gian tìm đúng trường hợp và tỷ lệ tìm sai trên cùng loại tác vụ, dùng dữ liệu giả lập hoặc dữ liệu được phép; đo mốc trước khi đặt mục tiêu. Cần tìm hiểu quy trình thật, độ cập nhật dữ liệu và điểm bắt đầu/kết thúc tác vụ. Thông tin tệp là ràng buộc đã có chứ không phải sở thích có thể bỏ qua bằng một trang tổng quan; tuy nhiên vẫn không suy ra mọi cửa hàng đều cần CSV.

**Bài 4.** Một bản quyết định đạt yêu cầu có thể như sau:

| Thành phần | Phương án gợi ý |
|---|---|
| Vấn đề và phạm vi bằng chứng | Người gửi yêu cầu nội bộ gặp trở ngại khi xác định người duyệt hoặc chuẩn bị hồ sơ, có thể làm chậm phê duyệt và gây bổ sung. Mốc `30/50 = 60%`; mười tác vụ cho thấy hai điểm khó nhưng chưa chứng minh chúng gây toàn bộ 20 yêu cầu chưa đạt. |
| Ba phương án | Hướng dẫn cách chọn người duyệt và chuẩn bị tài liệu bằng tài nguyên hiện có; gợi ý người duyệt dựa trên loại yêu cầu; kiểm tra danh mục tài liệu trước khi gửi. Chưa chọn bảng điều khiển vì việc nhìn tổng hợp chưa được chứng minh là nút thắt. |
| Điều cần học và phép thử | Thử giả thuyết “danh mục chuẩn bị giúp người gửi tạo hồ sơ đủ ngay lần đầu”. Cho người dùng làm tác vụ với dữ liệu giả lập có và không có hướng dẫn danh mục, cân bằng độ khó và thứ tự; quan sát tài liệu thiếu, thời gian, khả năng chọn đúng người duyệt. Phép thử này kiểm tra khả năng chuẩn bị, chưa chứng minh kết quả duyệt trong 48 giờ. |
| Đo sau khi đủ điều kiện thử vận hành | Theo dõi các yêu cầu hợp lệ mới tạo trong hai tuần thử, đếm mã duy nhất. Tử số là yêu cầu được duyệt trong 48 giờ tính từ lần gửi đầu và không bị trả lại; mẫu số là toàn bộ yêu cầu hợp lệ trong nhóm đã định. Chỉ chốt báo cáo sau khi yêu cầu cuối đã có đủ 48 giờ quan sát; hồ sơ thiếu log giữ trong mẫu số, chưa tính thành công và báo riêng. Không lấy thêm yêu cầu đã xử lý trước cửa sổ để làm đẹp tỷ lệ. |
| Bảo vệ và quyết định | Kiểm tra log quyền truy cập với người phụ trách an toàn; không nới quyền để tăng tốc duyệt. Dừng phép thử ngay khi có truy cập trái quyền; thiếu log thì chưa kết luận an toàn và tạm ngừng mở rộng. Cuối đợt, nếu đạt ít nhất 75%, bằng chứng chất lượng đầy đủ và không vi phạm bảo vệ thì cân nhắc mở từng nhóm; chưa đạt thì xem lại tác vụ và giả định. Không coi tỷ lệ này là bằng chứng nhân quả nếu chưa có thiết kế so sánh phù hợp. |

Ba tiêu chí nghiệm thu mẫu:

1. **Given** loại yêu cầu và người gửi đã được xác định, **When** mở danh mục chuẩn bị, **Then** thấy đúng danh mục tương ứng với loại yêu cầu và chỉ thấy nội dung trong quyền hiện có.
2. **Given** một tài liệu bắt buộc chưa được đính kèm, **When** kiểm tra trước khi gửi, **Then** chỉ rõ mục thiếu, giữ bản nháp và cho bổ sung; không thông báo hồ sơ đã đủ.
3. **Given** người gửi không có quyền xem một tài liệu liên quan, **When** thử mở qua luồng mới, **Then** từ chối truy cập và không lộ nội dung; nếu phép thử thực tế để lộ tài liệu thì dừng và xử lý sự cố theo điều kiện bảo vệ.

Chọn một cơ chế hẹp giúp trả lời giả định cụ thể trong thời gian giới hạn. Đạt tiêu chí giao diện chưa đủ để kết luận toàn bộ phê duyệt nhanh hơn; bản quyết định giữ riêng hai cấp bằng chứng này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã phát hành ba tính năng” chưa chứng minh người dùng đạt kết quả tốt hơn?
2. Một yêu cầu có tên giải pháp có phải bỏ đi hoàn toàn mới được coi là bắt đầu từ vấn đề không?
3. Khi số lượt mở màn hình tăng, những tình huống nào có thể khiến kết quả người dùng vẫn xấu đi?
4. Vì sao 40 ngày-cửa hàng không nhất thiết là 40 quan sát độc lập, và so sánh trước–sau chưa đủ kết luận nhân quả?
5. Nếu chưa đo được mốc hiện tại, cần làm gì thay vì điền một con số mục tiêu cho đủ biểu mẫu?
6. Khác biệt giữa tiêu chí nghiệm thu đầu ra và điều kiện mở rộng dựa trên kết quả là gì? Chỉ số chính đạt đích có cho phép bỏ qua chỉ số bảo vệ không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Ba tính năng chỉ mô tả đầu ra. Chúng có thể không được dùng, không giải quyết đúng khó khăn hoặc làm tác vụ phức tạp hơn; cần đo thay đổi trong hoàn thành công việc và chất lượng để đánh giá kết quả.
2. Không. Giữ đề nghị làm một phương án và hỏi công việc, hoàn cảnh, hậu quả cùng ràng buộc. Tệp theo định dạng bắt buộc vẫn có thể phải làm; điểm khác biệt là biết vì sao cần và kết quả nào phải kiểm tra, thay vì phủ nhận người đề nghị.
3. Người dùng có thể mở nhiều lần vì không hiểu trạng thái, thao tác bị lỗi hoặc phải quay lại sửa. Vì thế mức sử dụng cần đi cùng tỷ lệ hoàn tất đúng, công sức và lỗi, không được coi là lợi ích tự thân.
4. Nhiều ngày có thể thuộc cùng một cửa hàng với quy trình và nhân sự giống nhau, nên các quan sát có liên hệ. Trước–sau còn có thể khác khối lượng, mùa vụ hay hỗ trợ đi kèm; cần xem thành phần mẫu, có thiết kế so sánh phù hợp hoặc chỉ kết luận ở mức tín hiệu ban đầu.
5. Ghi rõ chưa đo, định nghĩa đơn vị và điều kiện tính, lập kế hoạch thu mốc cùng kiểm tra chất lượng dữ liệu. Có thể đặt câu hỏi học hỏi hoặc mức đích tạm thời có nhãn giả định, nhưng không trình bày một số tự đặt như dữ liệu thực tế.
6. Nghiệm thu kiểm tra đầu ra có đúng thiết kế và hoạt động an toàn theo tình huống thử hay không; điều kiện mở rộng còn đòi bằng chứng trong công việc thật. Không bỏ qua bảo vệ: nhanh hơn nhưng tăng khớp sai hoặc lộ dữ liệu vẫn là lý do dừng, điều tra và chưa mở rộng.

</details>

## Checklist nghiệm thu

- [ ] Mô tả vấn đề nêu nhóm người dùng, hoàn cảnh, khó khăn và hậu quả mà không khóa một tính năng duy nhất.
- [ ] Mỗi nhận định quan trọng có nguồn hoặc được ghi rõ là giả định; giới hạn mẫu và quan sát lặp được nêu.
- [ ] Phân biệt được đầu ra bàn giao, kết quả tác vụ và giả thuyết về tác động kinh doanh.
- [ ] Thước đo chính có tử số, mẫu số, đơn vị, điều kiện đủ, cửa sổ và quy tắc xử lý thiếu dữ liệu nhất quán.
- [ ] Mốc hiện tại có căn cứ hoặc ghi “chưa đo”; mức đích dự kiến không được trình bày như kết quả đã đạt.
- [ ] Chỉ số bảo vệ có cách kiểm tra và hành động khi xấu đi; thiếu dữ liệu bảo vệ không được coi là an toàn.
- [ ] So sánh được ít nhất ba cơ chế giải quyết, có phương án không xây mới và lý do chọn hoặc chưa chọn.
- [ ] Phép thử trả lời đúng giả định rủi ro nhất, có người chịu trách nhiệm và thời điểm quyết định tiếp tục, sửa hoặc dừng.
- [ ] Tiêu chí nghiệm thu bao gồm dữ liệu thiếu, trạng thái mơ hồ và ràng buộc bàn giao; quyền truy cập dữ liệu không bị mở rộng ngoài phạm vi.
- [ ] Báo cáo sau thử tách kết quả chính, tác dụng phụ và giới hạn nhân quả; có đường quay lại an toàn trước khi mở rộng.

## Ghi nhớ

Điểm cốt lõi của tư duy sản phẩm là giữ được liên hệ giữa **người dùng, vấn đề, kết quả, giải pháp và bằng chứng**. Khi liên hệ ấy rõ, đội có cơ sở để ưu tiên đúng hơn, giải thích lựa chọn, ra mắt có mục đích và điều chỉnh dựa trên giá trị thực sự tạo ra.

## Tài liệu tham khảo

1. [GOV.UK Service Manual — Learning about users and their needs](https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs)
   - Tra cách tìm hiểu công việc, viết và kiểm chứng nhu cầu dựa trên nghiên cứu; đặc biệt phân biệt vấn đề người dùng với giải pháp đã chọn sẵn.
2. [The Scrum Guide 2020 — Scrum Guides](https://scrumguides.org/scrum-guide.html)
   - Tra trách nhiệm tối đa hóa giá trị của Product Owner, Product Goal và việc kiểm tra, thích nghi; dùng để nối hướng sản phẩm với công việc thay vì chỉ đếm đầu ra.
3. [Google Research — Measuring the User Experience on a Large Scale: User-Centered Metrics for Web Applications](https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/)
   - Bài nghiên cứu của Kerry Rodden, Hilary Hutchinson và Xin Fu tại CHI 2010; tra khung HEART và quá trình nối mục tiêu sản phẩm với thước đo lấy người dùng làm trung tâm.
