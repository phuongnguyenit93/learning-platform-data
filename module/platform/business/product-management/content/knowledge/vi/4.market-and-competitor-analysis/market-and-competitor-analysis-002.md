# Phân tích xu hướng thị trường và thay đổi trong hành vi khách hàng

> **Trọng tâm bài học:** Phân tích tín hiệu thị trường và dữ liệu hành vi để xác định nhóm khách hàng nào đang thay đổi, thay đổi điều gì và bằng chứng đủ cho quyết định nào. **Nguyên tắc cốt lõi:** Luôn tách quan sát khỏi diễn giải, thay đổi cơ cấu khỏi thay đổi trong phân khúc, và ghi điều kiện bác bỏ trước khi biến tín hiệu thành ưu tiên sản phẩm.

## Mục tiêu học tập

- Phân biệt xu hướng dài hạn, mùa vụ, cú hích ngắn hạn và lỗi đo lường bằng các câu hỏi kiểm tra cụ thể.
- Thiết kế phạm vi nghiên cứu và sổ bằng chứng có nguồn gốc, kỳ dữ liệu, mẫu số cùng giới hạn đại diện.
- Tính tỷ lệ, chênh lệch điểm phần trăm và tỷ lệ chuẩn hóa theo cơ cấu để tránh diễn giải sai chỉ số tổng.
- Đối chiếu dữ liệu hành vi với nghiên cứu định tính để xây giả thuyết có thể bác bỏ.
- Soạn hồ sơ quyết định gồm phép thử, chỉ số chính, giới hạn an toàn và điều kiện xem lại trước khi mở rộng.

## Từ tín hiệu thị trường đến quyết định sản phẩm

Một Product Manager không theo dõi thị trường chỉ để biết điều gì đang được nhắc đến. Công việc quan trọng hơn là nhận ra nhu cầu, ràng buộc hoặc cách giải quyết vấn đề của khách hàng đang thay đổi như thế nào, rồi quyết định sản phẩm nên phản ứng ra sao.

Ví dụ, lượng tìm kiếm cho một loại giải pháp tăng có thể là dấu hiệu của nhu cầu mới, nhưng cũng có thể đến từ một chiến dịch truyền thông. Tỷ lệ hoàn thành một thao tác giảm có thể báo hiệu trải nghiệm không còn phù hợp, nhưng cũng có thể do sản phẩm vừa thu hút thêm một nhóm khách hàng có đặc điểm khác. Nếu diễn giải sai tín hiệu, đội ngũ có thể xây đúng thứ đang nổi nhưng không giải quyết được vấn đề đáng đầu tư.

Trong quản lý sản phẩm, phân tích xu hướng cần nối được chuỗi sau:

```mermaid
flowchart TD
    A["Tín hiệu quan sát được"] --> B["Kiểm tra nguồn, định nghĩa và mẫu số"]
    B --> C{"Dữ liệu có thể so sánh?"}
    C -->|Chưa| D["Sửa đo lường hoặc thu thập bổ sung"]
    D --> B
    C -->|Có| E["Tách cơ cấu và hành vi từng phân khúc"]
    E --> F["Đối chiếu bằng chứng và giải thích thay thế"]
    F --> G["Giả thuyết vấn đề và cơ hội sản phẩm"]
    G --> H["Kiểm chứng trước khi ưu tiên đầu tư"]
    H --> I{"Đủ bằng chứng và đạt giới hạn an toàn?"}
    I -->|Chưa| J["Theo dõi, sửa hoặc dừng giả thuyết"]
    J --> F
    I -->|Có| K["Ra mắt có đo lường và điều kiện xem lại"]
    K --> A
```

Sau bài học, người học cần có khả năng phân biệt xu hướng với biến động ngắn hạn, thiết kế một cách theo dõi có thể kiểm tra lại, kết hợp dữ liệu thị trường với dữ liệu hành vi, và chuyển kết quả phân tích thành một quyết định sản phẩm có điều kiện. Mục tiêu không phải dự đoán chắc chắn tương lai, mà là giảm rủi ro khi đặt cược vào tương lai.

## 1. Hiểu đúng điều đang thay đổi

### 1.1. Xu hướng thị trường là gì?

Trong bài học này, **xu hướng thị trường** là sự thay đổi có hướng của một hoặc nhiều yếu tố liên quan đến nhu cầu, khách hàng, giải pháp thay thế hoặc điều kiện cung ứng trong một phạm vi và khoảng thời gian xác định.

Một nhận định đủ rõ cần nói được:

- **Cái gì thay đổi:** tần suất sử dụng, kỳ vọng về tốc độ, cách mua, ngân sách, mức độ chấp nhận một giải pháp hoặc cách giải quyết vấn đề.
- **Ai thay đổi:** nhóm khách hàng, hoàn cảnh sử dụng, khu vực hoặc phân khúc nào.
- **So với đâu:** đường cơ sở nào, cùng kỳ hay giai đoạn trước, cùng nhóm hay khác nhóm.
- **Trong bao lâu:** một đợt ngắn, nhiều chu kỳ sử dụng, hay một thay đổi kéo dài.
- **Dựa vào đâu:** dữ liệu nào đã quan sát được và dữ liệu nào mới là suy đoán.

“Khách hàng muốn linh hoạt hơn” chưa phải nhận định đủ dùng. “Trong hai giai đoạn có người dùng mới được quan sát đủ bảy ngày, nhóm có lịch làm việc thay đổi có tỷ lệ điều chỉnh kế hoạch trong 24 giờ đầu tăng; thay đổi này xuất hiện đồng thời với các mô tả về khó khăn khi lên kế hoạch dài ngày” là một nhận định có thể tiếp tục kiểm tra. Không suy ra số lần sửa hay thời điểm sửa trung bình nếu dữ liệu chỉ ghi nhận có sửa trong cửa sổ hay không.

### 1.2. Hành vi khác với thái độ và ý định

| Loại thông tin | Ví dụ | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|---|
| Thái độ | “Tôi thích sản phẩm cho phép tùy chỉnh” | Cách người được hỏi đánh giá một thuộc tính | Họ sẽ dùng tùy chỉnh thường xuyên |
| Ý định | “Tháng tới tôi sẽ chuyển sang giải pháp khác” | Dự định tại thời điểm được hỏi | Việc chuyển đổi chắc chắn xảy ra |
| Hành vi trong sản phẩm | Người dùng sửa kế hoạch ba lần | Thao tác đã được hệ thống ghi nhận | Lý do họ sửa hoặc họ có hài lòng không |
| Hành vi ngoài sản phẩm | Người dùng dùng bảng tính để xử lý phần việc còn thiếu | Có một cách giải quyết thay thế trong bối cảnh đó | Tất cả khách hàng đều có cùng nhu cầu |
| Kết quả đạt được | Người dùng hoàn thành việc cần làm với ít bước hơn | Một kết quả đo được trong điều kiện quan sát | Kết quả sẽ giữ nguyên khi mở rộng tới mọi phân khúc |

Sự không trùng khớp giữa lời nói và hành động không đồng nghĩa khách hàng không trung thực. Họ có thể nhớ không đầy đủ, trả lời theo điều mình mong muốn, hoặc gặp ràng buộc khác khi thật sự sử dụng. Product Manager cần kết hợp các loại thông tin thay vì chọn một loại để phủ nhận loại còn lại.

### 1.3. Khách hàng thay đổi và tập khách hàng thay đổi là hai việc khác nhau

Giả sử một sản phẩm trước đây phục vụ chủ yếu người làm việc theo lịch cố định, nhưng chiến dịch mới thu hút nhiều người có lịch thay đổi. Chỉ số tổng thể có thể đổi ngay cả khi mỗi nhóm vẫn hành động như trước.

Vì vậy, luôn tách hai câu hỏi:

1. **Cùng một nhóm có hành động khác đi không?** Đây có thể là thay đổi hành vi bên trong phân khúc.
2. **Tỷ trọng các nhóm có thay đổi không?** Đây có thể là thay đổi cơ cấu khách hàng, kênh tiếp cận hoặc định vị.

Cả hai đều quan trọng, nhưng dẫn đến những quyết định khác nhau. Trường hợp thứ nhất có thể yêu cầu xem lại trải nghiệm. Trường hợp thứ hai có thể yêu cầu đánh giá lại khách hàng mục tiêu, thông điệp thu hút hoặc cách phân luồng người dùng mới.

## 2. Xác định phạm vi trước khi thu thập dữ liệu

Không thể theo dõi “toàn bộ thị trường” với cùng độ sâu. Phạm vi phân tích nên xuất phát từ một quyết định thực tế mà đội ngũ cần đưa ra.

Một câu hỏi nghiên cứu hữu ích có dạng:

> Đối với [nhóm khách hàng] đang cố [hoàn thành công việc] trong [bối cảnh], thay đổi nào trong [nhu cầu hoặc hành vi] có thể làm giảm hoặc tăng giá trị của [giải pháp hiện tại], và cần bằng chứng gì trước khi quyết định [hành động sản phẩm]?

Ví dụ giả định:

> Đối với người dùng mới có lịch làm việc không cố định, nhu cầu điều chỉnh kế hoạch ngắn hạn có đang trở nên quan trọng hơn không, và có đủ bằng chứng để thử một cách lập kế hoạch theo ngày thay cho việc ưu tiên kế hoạch tuần hay chưa?

Trước khi tìm số liệu, hãy viết ngắn gọn sáu giới hạn:

| Giới hạn | Cần xác định |
|---|---|
| Khách hàng | Ai được tính, ai không được tính; khách mới hay khách hiện hữu |
| Công việc cần làm | Kết quả khách hàng muốn đạt, không chỉ tên tính năng họ yêu cầu |
| Bối cảnh | Thiết bị, hoàn cảnh, tần suất phát sinh nhu cầu, ràng buộc thời gian hoặc ngân sách |
| Phạm vi cạnh tranh | Sản phẩm cùng loại, công cụ khác loại, cách làm thủ công và cả việc không làm gì |
| Thời gian | Khoảng quan sát, chu kỳ sử dụng và thời gian cần để thấy kết quả |
| Quyết định | Tiếp tục theo dõi, nghiên cứu thêm, thử nghiệm, đổi ưu tiên hay điều chỉnh định vị |

Không nên chỉ quan sát đối thủ có cùng danh mục. Nếu khách hàng chuyển từ ứng dụng lập kế hoạch sang một cuộc trao đổi nhanh trong nhóm, cuộc trao đổi đó cũng là giải pháp thay thế cho cùng một phần công việc. Phạm vi thị trường có ích khi nó bám vào vấn đề của khách hàng, không chỉ bám vào nhãn ngành.

## 3. Xây tập bằng chứng từ nhiều góc nhìn

### 3.1. Các nguồn dữ liệu và giới hạn của chúng

| Nguồn | Có thể giúp trả lời | Rủi ro diễn giải | Cách sử dụng thận trọng |
|---|---|---|---|
| Sự kiện sử dụng, phễu chuyển đổi | Hành động nào tăng, giảm hoặc bị bỏ dở? | Thiếu sự kiện, đổi định nghĩa, chỉ nhìn thấy hành vi trong sản phẩm | Kiểm tra cách ghi nhận, phiên bản và mẫu số |
| Cohort, tỷ lệ quay lại | Nhóm bắt đầu cùng thời điểm có tiếp tục dùng không? | Nhóm mới chưa đủ thời gian quan sát; kênh thu hút khác nhau | So sánh cùng độ trưởng thành và phân tách nhóm phù hợp |
| Phỏng vấn theo sự kiện gần đây | Khách hàng gặp tình huống gì, vì sao chọn cách làm đó? | Nhớ sai, chiều lòng người hỏi, mẫu nhỏ | Hỏi về lần gần nhất, yêu cầu mô tả trình tự và vật chứng được phép chia sẻ |
| Quan sát cách làm việc | Công việc thực sự diễn ra như thế nào? | Người tham gia thay đổi hành vi vì được quan sát | Ghi bối cảnh, phân biệt quan sát với lời giải thích |
| Khảo sát | Một mẫu trả lời phân bố nhu cầu ra sao? | Thiên lệch tự chọn, câu hỏi dẫn dắt, không phản hồi | Nêu khung mẫu, số người trả lời và giới hạn đại diện |
| Phản hồi hỗ trợ, đánh giá công khai | Vấn đề nào xuất hiện trong những người chủ động phản hồi? | Nhóm lên tiếng không đại diện cho toàn bộ khách hàng | Dùng để phát hiện giả thuyết, đối chiếu với dữ liệu khác |
| Báo cáo thị trường và dữ liệu công khai | Bối cảnh rộng, quy mô, động lực thay đổi | Định nghĩa khác, dữ liệu trễ, nguồn có lợi ích thương mại | Đọc phương pháp, thời điểm, phạm vi và định nghĩa chỉ số |
| Giá, thông điệp, thay đổi của đối thủ | Các bên cung ứng đang đặt cược vào điều gì? | Đối thủ cũng có thể đoán sai | Xem là tín hiệu về phía cung, không thay cho bằng chứng nhu cầu |
| Thử nghiệm sản phẩm | Một thay đổi cụ thể có tạo ra tác động không? | Phân nhóm sai, đo quá sớm, chỉ nhìn một chỉ số | Định nghĩa trước kết quả, nhóm so sánh và giới hạn an toàn |

Một bài đăng được nhiều nơi chép lại vẫn có thể chỉ bắt nguồn từ một khảo sát. Ba nguồn dẫn lại cùng một bộ dữ liệu không phải ba xác nhận độc lập. Khi tổng hợp, cần lần về nguồn gốc và xem các nguồn có thực sự bổ sung góc nhìn mới hay không.

### 3.2. Ghi một sổ bằng chứng có thể truy ngược

Một ghi chép tối thiểu gồm:

```text
Nhận định đang kiểm tra:
Nhóm khách hàng và bối cảnh:
Nguồn gốc / cách thu thập:
Thời điểm dữ liệu phản ánh:
Định nghĩa chỉ số / mẫu số:
Quan sát trực tiếp:
Diễn giải tạm thời:
Giải thích thay thế:
Giới hạn và dữ liệu còn thiếu:
Quyết định mà bằng chứng này có thể ảnh hưởng:
```

Tách “quan sát” và “diễn giải” là việc quan trọng. “Tỷ lệ sửa kế hoạch trong 24 giờ tăng” là quan sát. “Khách hàng không còn muốn lập kế hoạch tuần” là một diễn giải mạnh hơn nhiều và cần bằng chứng riêng.

Khi dữ liệu bên ngoài dùng cho quyết định thực tế, lưu nguồn, ngày xuất bản, kỳ dữ liệu và ngày truy cập. Một báo cáo mới xuất bản có thể mô tả dữ liệu của giai đoạn cũ. Cũng không nên ghép hai con số có nhãn giống nhau nếu một nguồn tính người dùng đăng ký còn nguồn kia tính người dùng hoạt động.

### 3.3. Thu thập có trách nhiệm

Chỉ thu thập dữ liệu cần cho câu hỏi nghiên cứu. Xin sự đồng ý phù hợp khi phỏng vấn, ghi âm hoặc xem tài liệu cá nhân; cho phép người tham gia bỏ qua phần họ không muốn chia sẻ. Khi báo cáo, ưu tiên số liệu tổng hợp và ví dụ đã loại thông tin nhận dạng. Nhóm quá nhỏ vẫn có nguy cơ bị nhận ra dù đã bỏ tên.

Không cần suy đoán các thuộc tính nhạy cảm để giải thích hành vi nếu có thể hỏi trực tiếp về bối cảnh sử dụng có liên quan. Mục tiêu là hiểu rào cản và công việc cần làm, không phải lập hồ sơ cá nhân vượt quá nhu cầu sản phẩm.

## 4. Phân biệt xu hướng với nhiễu và biến động có chu kỳ

### 4.1. Những hình dạng dễ bị nhầm

| Hiện tượng | Dấu hiệu cần tìm | Câu hỏi kiểm tra |
|---|---|---|
| Thay đổi mang tính cấu trúc | Ràng buộc hoặc cách giải quyết vấn đề thay đổi tương đối bền vững | Cơ chế nào khiến thay đổi có thể tiếp tục? |
| Tính mùa vụ | Mô thức lặp lại theo lịch hoặc chu kỳ hoạt động | Cùng giai đoạn ở các chu kỳ trước có tương tự không? |
| Chu kỳ kinh doanh hoặc ngân sách | Nhu cầu dao động theo chu kỳ dài hoặc kỳ phân bổ nguồn lực | Khách hàng đang đổi ưu tiên vì điều kiện tạm thời hay nhu cầu cốt lõi? |
| Cú hích ngắn hạn | Tăng hoặc giảm gắn với chiến dịch, sự kiện hay ưu đãi | Sau khi tác nhân kết thúc, hành vi còn duy trì không? |
| Hiệu ứng mới lạ | Dùng thử mạnh nhưng không lặp lại | Sau lần đầu, người dùng có quay lại và đạt kết quả không? |
| Lỗi đo lường | Bước nhảy trùng với thay đổi hệ thống ghi nhận | Có sự kiện đổi tên, bị gửi trùng hoặc bỏ sót không? |
| Thay đổi cơ cấu mẫu | Chỉ số tổng đổi khi tỷ trọng phân khúc đổi | Trong từng phân khúc, chỉ số có đổi theo không? |

Các loại này không loại trừ nhau. Một thay đổi dài hạn có thể bị che bởi mùa vụ. Một chiến dịch có thể vừa tạo cú tăng ngắn hạn vừa đưa vào sản phẩm một phân khúc mới thực sự có giá trị.

Không có quy tắc chung rằng “tăng ba tháng là xu hướng”. Độ dài cần quan sát phụ thuộc chu kỳ hành vi. Một sản phẩm dùng hằng ngày và một sản phẩm chỉ dùng lúc gia hạn hợp đồng cần những cửa sổ đánh giá khác nhau.

### 4.2. Tìm cơ chế, không chỉ tìm đường biểu diễn đi lên

Một giả thuyết về xu hướng vững hơn khi giải thích được:

1. **Tác nhân:** điều gì trong bối cảnh đã thay đổi?
2. **Ràng buộc hoặc động lực:** vì sao điều đó làm khách hàng phải hành động khác?
3. **Hành vi trung gian:** họ bắt đầu làm gì, ngừng làm gì hoặc đổi thứ tự ra sao?
4. **Kết quả:** thay đổi đó giúp hoặc cản trở công việc cần làm thế nào?
5. **Điều kiện duy trì:** điều gì phải tiếp tục đúng để xu hướng tồn tại?

Ví dụ giả định: lịch làm việc khó dự đoán hơn có thể làm kế hoạch dài ngày nhanh mất hiệu lực; người dùng phải điều chỉnh thường xuyên; một công cụ giảm chi phí điều chỉnh có thể tạo giá trị. Tuy nhiên, nếu người dùng sửa nhiều chỉ vì màn hình nhập sai ngày, giải pháp đúng là sửa lỗi giao diện, không phải đổi chiến lược sản phẩm.

Cơ chế hợp lý giúp thiết kế câu hỏi và thử nghiệm tốt hơn. Nó không tự chứng minh quan hệ nhân quả.

## 5. Đọc dữ liệu hành vi mà không bỏ qua mẫu số

### 5.1. Chuẩn hóa định nghĩa trước khi so sánh

Với mỗi chỉ số, cần xác định đơn vị tính, sự kiện, điều kiện đủ và cửa sổ quan sát. “Người dùng hoạt động” chỉ có ích khi mọi người hiểu giống nhau về hoạt động nào được tính.

Ví dụ:

> Tỷ lệ điều chỉnh sớm = số người dùng mới có ít nhất một lần tự sửa kế hoạch trong 24 giờ sau khi tạo kế hoạch đầu tiên / số người dùng mới đã tạo kế hoạch đầu tiên và đã được quan sát đủ 24 giờ.

Trong định nghĩa này:

- Một người sửa năm lần vẫn chỉ được tính một lần trong tử số.
- Những lần hệ thống tự sửa không được tính là hành vi chủ động.
- Người mới tạo kế hoạch được hai giờ chưa đủ điều kiện vào cửa sổ so sánh này.
- Phải dùng cùng quy tắc múi giờ và cùng cách nhận dạng người dùng giữa các giai đoạn.

Công thức thông dụng:

```text
Tỷ lệ hành vi = Số đơn vị thực hiện hành vi / Số đơn vị đủ điều kiện

Chênh lệch điểm phần trăm = Tỷ lệ sau (%) - Tỷ lệ trước (%)

Thay đổi tương đối = (Tỷ lệ sau - Tỷ lệ trước) / Tỷ lệ trước
```

Tỷ lệ tăng từ 30% lên 50% là tăng **20 điểm phần trăm**, tương đương tăng khoảng **66,7% tương đối**. Hai cách mô tả trả lời các câu hỏi khác nhau. Nếu tỷ lệ gốc bằng 0, không dùng công thức thay đổi tương đối này.

### 5.2. Đọc đồng thời quy mô, tỷ lệ và cơ cấu

Số lượt dùng tăng có thể chỉ do có nhiều người dùng hơn. Tỷ lệ tăng có thể chỉ do một nhóm ít sử dụng đã rời khỏi tập dữ liệu. Vì vậy, khi báo cáo một xu hướng, nên đặt cạnh nhau:

- Quy mô tập khách hàng đủ điều kiện.
- Số khách hàng thực hiện hành vi.
- Tỷ lệ hành vi và chênh lệch so với đường cơ sở.
- Tỷ trọng từng phân khúc và kết quả trong từng phân khúc.
- Độ dài quan sát và mức độ không chắc chắn.

Nếu công việc cần làm chỉ phát sinh một lần mỗi tháng, một người không mở ứng dụng trong tuần chưa chắc đã rời bỏ sản phẩm. Chỉ số quay lại phải gắn với chu kỳ tạo giá trị, không mặc định càng mở nhiều càng tốt.

### 5.3. Dùng chuỗi thời gian và cohort để trả lời các câu hỏi khác nhau

**Chuỗi thời gian** cho thấy tổng quan thay đổi theo ngày, tuần hoặc tháng. Nó hữu ích để nhận diện thời điểm biến động và đối chiếu với lịch chiến dịch, phát hành hoặc thay đổi vận hành.

**Cohort** là nhóm được xác định theo một thời điểm hoặc sự kiện chung, chẳng hạn tuần tạo kế hoạch đầu tiên. Nó giúp so sánh hành vi sau cùng một khoảng thời gian kể từ lúc bắt đầu.

Khi đọc cohort, cần tránh:

- So sánh kết quả 30 ngày của nhóm cũ với kết quả mới có bảy ngày của nhóm mới.
- Gộp khách đã trả tiền lâu năm với người vừa thử sản phẩm mà không phân tách.
- Chỉ phân tích người còn hoạt động và bỏ qua người đã dừng dùng.
- Chọn lại phân khúc sau khi thấy kết quả để tạo ra câu chuyện đẹp hơn.

Có thể bắt đầu từ các phân khúc có lý do trước: công việc cần làm, mức độ kinh nghiệm, bối cảnh lịch làm việc hoặc kênh thu hút. Nếu phát hiện một nhóm mới trong quá trình khám phá, hãy coi đó là giả thuyết cần xác nhận ở dữ liệu khác, thay vì lập tức xem là quy luật.

## 6. Sản phẩm mẫu: hồ sơ quyết định cho Lịch Gọn

Toàn bộ tên, số liệu và kết quả nghiên cứu trong tình huống này là **giả định phục vụ học tập**, không mô tả một thị trường có thật.

### 6.1. Câu hỏi và dữ liệu

Sản phẩm “Lịch Gọn” cho phép người dùng lập kế hoạch tuần và điều chỉnh công việc. Đội ngũ nhận thấy nhiều phản hồi muốn lập kế hoạch ngắn hơn. Product Manager cần quyết định có nên thử một trải nghiệm theo ngày cho nhóm có lịch làm việc thay đổi hay không.

Hai giai đoạn A và B đều dài tám tuần. Bảng chỉ gồm người dùng mới đã tạo kế hoạch đầu tiên và đã được quan sát đủ bảy ngày. Mỗi người chỉ thuộc một giai đoạn; nhóm lịch làm việc được ghi nhận bằng cùng một câu hỏi lúc bắt đầu, không suy ra từ hành vi sửa kế hoạch.

Hai chỉ số được định nghĩa như sau:

- **Điều chỉnh sớm:** có ít nhất một lần tự sửa kế hoạch trong 24 giờ đầu.
- **Duy trì tương tác bảy ngày:** sau thời điểm tạo kế hoạch đầu tiên, quay lại cập nhật kế hoạch vào ít nhất ba ngày khác nhau trong bảy ngày tiếp theo. Đây là chỉ số tương tác trong sản phẩm, không chứng minh người dùng hoàn thành công việc ngoài đời.

| Giai đoạn | Bối cảnh lịch làm việc | Người đủ điều kiện | Người điều chỉnh sớm | Người duy trì tương tác bảy ngày |
|---|---|---:|---:|---:|
| A | Tương đối ổn định | 700 | 70 | 420 |
| A | Thường xuyên thay đổi | 300 | 90 | 120 |
| A | Tổng | 1.000 | 160 | 540 |
| B | Tương đối ổn định | 480 | 48 | 288 |
| B | Thường xuyên thay đổi | 720 | 360 | 288 |
| B | Tổng | 1.200 | 408 | 576 |

Trước khi diễn giải, giả sử đội ngũ đã xác nhận định nghĩa sự kiện không đổi, dữ liệu không bị gửi trùng, và các hàng tổng được tính từ đúng hai phân khúc đã nêu.

### 6.2. Những điều dữ liệu thực sự cho biết

**Thứ nhất, cơ cấu người dùng đã thay đổi.** Nhóm có lịch thường xuyên thay đổi tăng từ 300/1.000 = 30% lên 720/1.200 = 60%. Đây là mức tăng 30 điểm phần trăm trong tỷ trọng người dùng mới của sản phẩm. Nó chưa chứng minh tỷ trọng nhóm này trong toàn thị trường cũng tăng như vậy.

**Thứ hai, hành vi điều chỉnh sớm thay đổi trong một phân khúc.**

- Nhóm lịch ổn định: 70/700 = 10%, sau đó 48/480 = 10%.
- Nhóm lịch thay đổi: 90/300 = 30%, sau đó 360/720 = 50%.
- Toàn bộ mẫu: 160/1.000 = 16%, sau đó 408/1.200 = 34%.

Mức tăng tổng thể từ 16% lên 34% kết hợp cả thay đổi cơ cấu lẫn thay đổi hành vi trong nhóm lịch thay đổi. Chỉ nhìn số tổng sẽ không phân biệt được hai thành phần này.

**Thứ ba, tỷ lệ duy trì tương tác tổng thể giảm nhưng tỷ lệ trong từng nhóm không giảm.**

```text
Giai đoạn A:
  Nhóm ổn định: 420 / 700 = 60%
  Nhóm thay đổi: 120 / 300 = 40%
  Tổng:         540 / 1.000 = 54%

Giai đoạn B:
  Nhóm ổn định: 288 / 480 = 60%
  Nhóm thay đổi: 288 / 720 = 40%
  Tổng:         576 / 1.200 = 48%
```

Số người duy trì tương tác tăng từ 540 lên 576, tăng khoảng 6,7%. Tỷ lệ tổng thể lại giảm sáu điểm phần trăm vì nhóm có tỷ lệ 40% chiếm tỷ trọng lớn hơn. Không nên kết luận rằng trải nghiệm của cả hai nhóm đều xấu đi.

Có thể kiểm tra ảnh hưởng cơ cấu bằng cách giữ tỷ trọng của A và áp dụng tỷ lệ từng nhóm ở B:

```text
Tỷ lệ điều chỉnh sớm ở B nếu giữ cơ cấu A:
  70% × 10% + 30% × 50% = 22%

Tỷ lệ duy trì tương tác ở B nếu giữ cơ cấu A:
  70% × 60% + 30% × 40% = 54%
```

Với đường cơ sở này, tỷ lệ điều chỉnh sớm vẫn tăng từ 16% lên 22%, còn tỷ lệ duy trì tương tác không đổi. Phép giữ cơ cấu giúp đọc dữ liệu; nó không xác định nguyên nhân. Mức phân rã cũng phụ thuộc đường cơ sở được chọn, nên cần nói rõ cách tính.

### 6.3. Những điều còn chưa biết

Ít nhất bốn giải thích vẫn cần kiểm tra:

1. Nhóm lịch thay đổi thực sự gặp nhiều tình huống cần điều chỉnh hơn.
2. Kênh thu hút mới đưa vào những người có nhu cầu khác, dù họ cùng chọn nhãn “lịch thường xuyên thay đổi”.
3. Màn hình tạo kế hoạch khiến nhóm này dễ chọn nhầm, nên sửa sớm là dấu hiệu của lỗi trải nghiệm.
4. Một chiến dịch hoặc giai đoạn công việc đặc thù làm hành vi tăng tạm thời.

Đội ngũ có thể tiếp tục bằng cách so sánh theo kênh và tuần bắt đầu, xem phễu tại bước tạo kế hoạch, kiểm tra thời điểm phát hành, rồi phỏng vấn người vừa điều chỉnh và người không điều chỉnh.

Giả sử một vòng phỏng vấn giả định gồm 12 người: tám người thuộc nhóm lịch thay đổi và bốn người thuộc nhóm ổn định. Trong tám người đầu, sáu người kể lại lần kế hoạch bị thay đổi bởi công việc phát sinh; hai người kể rằng họ sửa vì chọn nhầm ngày. Đây là bằng chứng về **hai cơ chế có thể tồn tại**, không phải kết luận rằng 75% toàn bộ phân khúc có cùng nguyên nhân. Mẫu phỏng vấn nhỏ, được chọn để khám phá, không dùng thay cho ước lượng tỷ lệ đại diện.

### 6.4. Kết luận có điều kiện

Một kết luận phù hợp là:

> Trong tập người dùng mới của Lịch Gọn, nhóm có lịch làm việc thay đổi đang chiếm tỷ trọng lớn hơn. Nhóm này có tỷ lệ điều chỉnh sớm tăng, trong khi chỉ số duy trì tương tác bảy ngày chưa cải thiện. Có cơ sở để nghiên cứu và thử cách giảm công sức điều chỉnh cho nhóm này; chưa đủ cơ sở để nói toàn thị trường đã chuyển sang lập kế hoạch theo ngày hoặc để bỏ trải nghiệm theo tuần.

Cách kết luận này giữ được giá trị hành động mà không biến dữ liệu quan sát thành một tuyên bố thị trường quá rộng.

### 6.5. Hồ sơ đầu ra hoàn chỉnh và quy tắc xử lý ngoại lệ

Hồ sơ dưới đây chốt vòng phân tích từ câu hỏi, số liệu, giải thích đến hành động. Đây là sản phẩm đầu ra của Product Manager ở giai đoạn này, không phải thông báo rằng tính năng đã chứng minh hiệu quả. Các quy tắc là giả định học tập để đội ngũ có thể thực thi nhất quán.

| Trường của hồ sơ | Nội dung đã chốt từ tình huống |
|---|---|
| Quyết định cần đưa ra | Có thử giảm công sức điều chỉnh kế hoạch cho người dùng mới có lịch thay đổi hay không; chưa quyết định thay toàn bộ kế hoạch tuần |
| Phạm vi và chất lượng đầu vào | Hai giai đoạn A/B dài tám tuần; chỉ người đã tạo kế hoạch và đủ bảy ngày; phân khúc ghi cùng câu hỏi đầu vào; định nghĩa sự kiện và nhận dạng người dùng không đổi |
| Quan sát chính | Tỷ trọng nhóm lịch thay đổi: 30% → 60%; điều chỉnh sớm trong nhóm: 30% → 50%; duy trì của nhóm: 40% → 40%; duy trì tổng: 54% → 48% |
| Kiểm tra cơ cấu | Dùng trọng số A cho tỷ lệ B: điều chỉnh sớm 22%, duy trì 54%; không đọc mức tổng 48% như bằng chứng mọi nhóm đều giảm |
| Bằng chứng định tính | Sáu trong tám người lịch thay đổi kể về việc phát sinh, hai kể về chọn nhầm ngày; dùng để khám phá cơ chế, không ước lượng tỷ lệ thị trường |
| Giả thuyết ưu tiên | Một phần nhóm lịch thay đổi gặp chi phí cập nhật cao khi công việc phát sinh; giảm thao tác dời việc có thể cải thiện kết quả sử dụng |
| Hành động ngay | Người phụ trách nghiên cứu xác minh hai cơ chế bằng quan sát nhiệm vụ và đối chiếu theo kênh/cohort; người phụ trách trải nghiệm xử lý lỗi chọn ngày riêng |
| Hành động có điều kiện | Sau khi đo lường và lỗi nhập được kiểm soát, thử cách dời việc nhanh ở phạm vi nhỏ theo mục 9; giữ trải nghiệm tuần cho nhóm hiện tại |
| Kết quả và rào chắn | Chỉ số chính là duy trì tương tác bảy ngày của toàn bộ nhóm đủ điều kiện được phân bổ; mức cải thiện có ý nghĩa giả định là +5 điểm phần trăm; không chấp nhận lỗi mất công việc do thay đổi |
| Chủ sở hữu và điểm xem lại | PM chịu trách nhiệm quyết định; người phân tích kiểm tra dữ liệu; xem lại khi cohort đã đủ cửa sổ và phép thử đạt kế hoạch quy mô/độ chính xác đã chốt trước khi chạy |
| Kết luận hiện tại | Có cơ sở để nghiên cứu và chuẩn bị thử nhỏ, chưa có bằng chứng nhân quả hay bằng chứng cho toàn thị trường; không mở rộng chỉ từ dữ liệu A/B quan sát |

**Bảng quyết định dùng khi nghiệm thu bằng chứng:** Đọc theo thứ tự từ trên xuống. Mốc +5 điểm phần trăm chỉ là tiêu chí kinh doanh của ca giả định; thiết kế thống kê và quy mô cần được chốt trước khi triển khai, không lấy một ước lượng điểm đơn lẻ làm kết luận.

| Điều kiện quan sát | Hành động | Vì sao |
|---|---|---|
| Có lỗi làm mất công việc do thay đổi, dù chỉ số chính tăng | Dừng mở rộng, đưa người bị ảnh hưởng về trải nghiệm an toàn và xác minh lỗi | Rào chắn chất lượng có quyền phủ quyết chỉ số tăng trưởng |
| Đổi định nghĩa sự kiện hoặc cohort chưa đủ bảy ngày | Tạm ngừng so sánh, kiểm tra khả năng ánh xạ cùng định nghĩa hoặc chờ đủ cửa sổ | Chưa có dữ liệu tương đương để diễn giải hành vi |
| Đo lường sạch nhưng quan sát cho thấy vấn đề chủ yếu là nhập sai ngày | Ưu tiên sửa lỗi nhập và đo lại; chưa đổi định vị sang kế hoạch ngày | Cơ chế vấn đề khác với giả thuyết về nhu cầu linh hoạt |
| Phép thử hợp lệ nhưng khoảng bất định còn bao gồm cả không cải thiện và cải thiện +5 điểm phần trăm | Ghi chưa đủ bằng chứng; chỉ kéo dài hoặc thiết kế lại theo quy tắc đã định, không tự tuyên bố thắng | Chưa phân biệt được các kết quả dẫn tới quyết định khác nhau |
| Có cải thiện đạt tiêu chí đã định, rào chắn đạt và phạm vi áp dụng rõ | Mở rộng từng bước cho nhóm mục tiêu; tiếp tục theo dõi theo kênh và cohort | Chỉ suy rộng trong phạm vi có bằng chứng, không mặc định đúng cho mọi người |

**Ba lựa chọn thiết kế cần bảo vệ:**

1. **Giữ phân khúc theo bối cảnh đầu vào, không theo hành vi sửa.** Nếu định nghĩa “người cần linh hoạt” bằng chính việc họ sửa nhiều, phân tích sẽ tự xác nhận kết luận; câu hỏi đầu vào tạo nhóm so sánh độc lập với chỉ số cần đọc.
2. **Tách hai cơ chế trước khi chọn giải pháp.** Lỗi nhập và việc phát sinh đều tạo ra cùng sự kiện sửa kế hoạch nhưng cần phản ứng khác nhau; quan sát nhiệm vụ giúp tránh xây tính năng lớn để che lỗi giao diện.
3. **Giữ một quyết định đảo ngược được và đo kết quả trên toàn bộ nhóm được phân bổ.** Thử nhỏ tránh cam kết lộ trình sớm; không chỉ đo người bấm tính năng vì họ là tập tự chọn có thể khác những người còn lại.

Nhánh biên cần lưu ý: nếu một kênh mới chỉ có 20 người đủ cửa sổ, không dùng tỷ lệ dao động của kênh đó để kết luận xu hướng riêng. Ghi cả tử số/mẫu số, giữ kết luận ở mức khám phá và thu thêm bằng chứng phù hợp; không gộp tùy tiện với kênh khác chỉ để tạo kết quả đẹp.

## 7. Chuyển tín hiệu thành giả thuyết có thể bác bỏ

Một giả thuyết hữu ích không chỉ dự đoán điều đội ngũ mong muốn. Nó phải nói rõ quan sát nào sẽ khiến đội ngũ giảm niềm tin hoặc đổi hướng.

Mẫu viết:

> Chúng tôi cho rằng [nhóm khách hàng] gặp [vấn đề] do [cơ chế]. Nếu giảm [rào cản cụ thể], họ sẽ đạt [kết quả có thể đo]. Chúng tôi sẽ giảm niềm tin nếu [bằng chứng phản bác].

Áp dụng cho Lịch Gọn:

> Chúng tôi cho rằng một phần người dùng có lịch thay đổi tốn công cập nhật kế hoạch tuần khi có việc phát sinh. Nếu cho phép dời phần việc chưa làm sang ngày khác với ít thao tác hơn, họ có thể duy trì việc cập nhật kế hoạch tốt hơn. Chúng tôi sẽ giảm niềm tin nếu quan sát cho thấy phần lớn khó khăn đến từ chọn nhầm ngày, hoặc thử nghiệm giảm thao tác nhưng không cải thiện kết quả sử dụng có ý nghĩa.

Không nên gộp mọi giả định vào một phép thử duy nhất:

| Giả định | Bằng chứng cần tìm | Nếu giả định sai |
|---|---|---|
| Vấn đề thực sự tồn tại | Sự kiện gần đây, cách đối phó hiện tại, chi phí thời gian hoặc công sức | Chưa nên xây giải pháp |
| Vấn đề đủ quan trọng | Người dùng đã tìm cách xử lý, chấp nhận đổi quy trình hoặc bỏ công để giải quyết | Hạ ưu tiên so với vấn đề cấp thiết hơn |
| Giải pháp được hiểu và dùng được | Quan sát người dùng thực hiện nhiệm vụ với mẫu thử | Sửa cách tương tác trước khi thử tác động lớn |
| Giải pháp cải thiện kết quả | Thử nghiệm có nhóm so sánh và thời gian quan sát phù hợp | Xem lại cơ chế tạo giá trị |
| Cơ hội phù hợp kinh doanh | Quy mô tiếp cận, chi phí phục vụ và khả năng tạo giá trị bền vững | Điều chỉnh phạm vi hoặc chọn cơ hội khác |

Độ tin cậy nên được giải thích bằng bằng chứng và giới hạn, không chỉ gắn một nhãn “cao” hoặc “thấp”. Nếu dùng nhãn để giao tiếp, đi kèm một câu như: “Trung bình về sự tồn tại của vấn đề trong nhóm đã nghiên cứu; thấp về mức phổ biến trong thị trường rộng hơn”.

## 8. Từ giả thuyết đến ưu tiên và lộ trình

### 8.1. Xu hướng lớn không tự động là cơ hội tốt

Một thay đổi đáng chú ý chỉ trở thành cơ hội sản phẩm khi đội ngũ trả lời được:

- Vấn đề có quan trọng với nhóm khách hàng mình có thể phục vụ không?
- Khách hàng đang dùng giải pháp thay thế nào và bất tiện ở đâu?
- Sản phẩm có lợi thế hợp lý để giải quyết phần việc này không?
- Có thể tiếp cận nhóm đó bằng kênh phù hợp không?
- Giá trị tạo ra có tương xứng chi phí xây dựng, vận hành và hỗ trợ không?
- Cơ hội có củng cố định vị hay làm sản phẩm mất tập trung?

Không nên lấy quy mô thị trường rộng rồi mặc định toàn bộ là cơ hội của một tính năng. Cần thu hẹp từ người có vấn đề, sang người có thể tiếp cận, sang người có khả năng dùng và nhận được giá trị.

### 8.2. So sánh các phản ứng khác nhau

Trong tình huống Lịch Gọn, ít nhất có bốn phương án:

| Phương án | Khi nào hợp lý | Rủi ro cần xem |
|---|---|---|
| Chỉ tiếp tục theo dõi | Tín hiệu yếu hoặc chưa ổn định | Chậm học nếu vấn đề thực sự đang tăng |
| Sửa lỗi chọn ngày | Vấn đề chủ yếu ở thao tác nhập ban đầu | Không giải quyết nhu cầu điều chỉnh thật |
| Thử cách dời việc nhanh trong phạm vi nhỏ | Có bằng chứng về công sức điều chỉnh và giải pháp kiểm chứng được | Có thể tăng thao tác mà không tăng giá trị |
| Điều chỉnh thông điệp hoặc kênh thu hút | Khách mới đến với kỳ vọng không phù hợp | Bỏ lỡ một phân khúc mới nếu chỉ bảo vệ khách hàng cũ |

Đội ngũ có thể ưu tiên một thử nghiệm nhỏ trước một hạng mục xây dựng lớn. Đó vẫn là tiến triển của lộ trình: lộ trình ghi rõ việc cần học và điều kiện mở rộng, thay vì biến giả định thành cam kết phát hành.

Một mục lộ trình theo hướng này có thể viết:

> Kiểm chứng việc giảm công sức điều chỉnh kế hoạch cho người có lịch thay đổi. Chỉ mở rộng sau khi chứng minh được cải thiện kết quả sử dụng và không gây nhầm lẫn cho nhóm lịch ổn định.

## 9. Thiết kế kiểm chứng và chuẩn bị ra mắt

### 9.1. Chọn phép thử theo mức độ chưa biết

Nếu chưa hiểu vấn đề, tiếp tục quan sát và phỏng vấn theo tình huống thực tế. Nếu đã hiểu vấn đề nhưng chưa rõ cách tương tác, dùng mẫu thử để kiểm tra người dùng có hiểu và làm được hay không. Nếu cần ước lượng tác động lên hành vi trong sản phẩm, mới triển khai phép thử trên sản phẩm với thiết kế phù hợp.

Mỗi phép thử phải nói rõ nó **không** trả lời điều gì. Một mẫu thử được năm người dùng thao tác thành công có thể chỉ ra vấn đề về cách dùng, nhưng không chứng minh tính năng sẽ nâng tỷ lệ duy trì trong toàn bộ phân khúc. Một nút “quan tâm” đo được sự chú ý ban đầu, không đo được việc sử dụng lặp lại. Nếu thử một khái niệm chưa sẵn sàng, cần thông báo trung thực thay vì để người dùng tưởng đã nhận được một khả năng thực tế.

### 9.2. Ví dụ một kế hoạch thử nghiệm nhỏ

Với Lịch Gọn, giả sử đội ngũ đã xử lý lỗi chọn ngày riêng và muốn kiểm tra cách dời việc nhanh. Kế hoạch học tập giả định:

- **Đối tượng:** người dùng mới thuộc nhóm lịch thay đổi, đáp ứng cùng điều kiện vào thử nghiệm.
- **Phân nhóm:** ngẫu nhiên ở cấp người dùng; một người giữ nguyên nhóm trong suốt phép thử. Nhóm so sánh dùng trải nghiệm hiện có.
- **Thay đổi:** thêm cách dời phần việc chưa làm, không đồng thời thay giá, thông điệp thu hút và toàn bộ quy trình tạo kế hoạch.
- **Chỉ số chính:** tỷ lệ duy trì tương tác bảy ngày theo định nghĩa đã nêu, tính trên toàn bộ người được phân nhóm đủ điều kiện và đã quan sát đủ thời gian, không chỉ người bấm tính năng.
- **Mức cải thiện có ý nghĩa với quyết định:** ví dụ từ đường cơ sở 40% lên 45%, tức tăng năm điểm phần trăm. Đây là ngưỡng kinh doanh giả định, không phải chuẩn chung.
- **Chỉ số chẩn đoán:** tỷ lệ tìm thấy thao tác, tỷ lệ hoàn tất dời việc và thời gian hoàn tất nhiệm vụ tương đương.
- **Giới hạn an toàn:** không tăng lỗi làm mất công việc, không tạo nhầm lẫn đáng kể và không tăng gánh nặng hỗ trợ vượt mức đã thống nhất.
- **Thời gian và quy mô:** xác định trước theo lưu lượng, đường cơ sở, mức cải thiện cần phát hiện và độ chính xác mong muốn; để mọi cohort đủ bảy ngày. Không chọn một số ngày tùy ý chỉ để kết thúc sớm.
- **Cách ra quyết định:** đọc cả độ lớn tác động và khoảng bất định. Nếu dữ liệu chưa phân biệt được cải thiện có ý nghĩa với không cải thiện, ghi là chưa đủ bằng chứng, không tuyên bố thắng.

Số người bấm tính năng là chỉ số chẩn đoán, không nên làm thước đo thành công duy nhất. Một tính năng có thể được bấm nhiều vì người dùng bị rối hoặc phải sửa lại nhiều lần. Ngược lại, một công cụ xử lý vấn đề hiệu quả hơn đôi khi làm số lượt mở giảm.

Phân nhóm ngẫu nhiên giúp kiểm tra tác động của thay đổi sản phẩm trong tập thử nghiệm. Nó không tự chứng minh một xu hướng thị trường rộng, và kết quả ở người dùng mới không tự mở rộng sang khách hàng lâu năm.

### 9.3. Mở rộng có điều kiện

Nếu có đủ bằng chứng để ra mắt, kế hoạch cần gắn với phân khúc và lời hứa giá trị đã kiểm chứng. Ví dụ, thông điệp “dễ điều chỉnh khi lịch đổi” chính xác hơn việc tuyên bố “cách lập kế hoạch mới dành cho mọi người”.

Khi mở rộng, tiếp tục theo dõi chất lượng dữ liệu, kết quả theo phân khúc và chi phí phục vụ. Tác động trong phạm vi thử nghiệm có thể khác khi khách hàng mới đến từ một kênh khác hoặc ít được hướng dẫn hơn. Ghi trước điều kiện tạm dừng, sửa hoặc thu hẹp thay đổi để việc điều chỉnh không phụ thuộc cảm tính sau ra mắt.

## 10. Thiết lập nhịp theo dõi và cập nhật nhận định

Theo dõi xu hướng không phải lập một báo cáo rồi coi kết luận là cố định. Một chu kỳ làm việc có thể gồm:

1. **Thu tín hiệu:** ghi các thay đổi đáng chú ý từ dữ liệu sử dụng, phản hồi và bối cảnh thị trường.
2. **Kiểm tra chất lượng:** xác nhận định nghĩa, phạm vi, độ mới và tính độc lập của nguồn.
3. **Phân đoạn:** xem thay đổi ở đâu, với ai, từ thời điểm nào.
4. **Đối chiếu:** tìm bằng chứng bổ sung và bằng chứng trái chiều.
5. **Cập nhật giả thuyết:** giữ, thu hẹp, mở rộng hoặc bỏ nhận định cũ.
6. **Ra quyết định:** theo dõi tiếp, nghiên cứu, thử nghiệm hoặc đầu tư.
7. **Ghi kết quả:** sau hành động, xem dự đoán nào đúng và giả định nào sai.

Tần suất theo dõi nên phù hợp với tốc độ thay đổi và chu kỳ sử dụng. Dữ liệu vận hành có thể cần xem thường xuyên để phát hiện bất thường, nhưng quyết định chiến lược không nên đổi theo từng ngày dao động. Theo dõi thường xuyên không đồng nghĩa phản ứng liên tục.

Một ghi chép quyết định nên giữ được: câu hỏi ban đầu, bằng chứng tại thời điểm quyết định, điều còn chưa biết, hành động đã chọn, người chịu trách nhiệm theo dõi, và điều kiện xem lại. Khi kết quả khác dự kiến, nhóm có thể học từ giả định sai thay vì viết lại câu chuyện như thể điều đó đã rõ từ đầu.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao gây hại | Cách sửa |
|---|---|---|
| Coi chủ đề được nhắc nhiều là nhu cầu đã được xác nhận | Sự chú ý không đồng nghĩa nhu cầu, khả năng chi trả hoặc sử dụng lặp lại | Tìm hành vi, công việc thực tế và kết quả khách hàng muốn đạt |
| Suy từ khách hàng của mình ra toàn thị trường | Tập người dùng chịu ảnh hưởng của định vị và kênh thu hút | Giới hạn kết luận; bổ sung mẫu hoặc dữ liệu bên ngoài phù hợp |
| Chỉ báo cáo phần trăm tăng | Che đường cơ sở nhỏ hoặc quy mô không đáng kể | Đưa số tuyệt đối, mẫu số và chênh lệch điểm phần trăm |
| Dùng số trung bình cho mọi người | Bỏ qua khác biệt phân khúc và cơ cấu | Xem phân phối, các nhóm liên quan và cohort |
| Lấy thay đổi của đối thủ làm bằng chứng khách hàng muốn | Đối thủ có thể đang thử hoặc phản ứng với vấn đề riêng | Dùng làm giả thuyết, đối chiếu với nhu cầu thực |
| Cho rằng hai biến cùng tăng là quan hệ nhân quả | Có thể cùng bị tác động bởi biến thứ ba | Nêu giải thích thay thế; thiết kế phép kiểm chứng phù hợp |
| Gọi dữ liệu thiếu là “không có nhu cầu” | Chưa quan sát được khác với đã bác bỏ | Phân biệt thiếu bằng chứng, bằng chứng phản bác và bằng chứng ủng hộ |
| Mở rộng sau một kết quả đẹp đơn lẻ | Có thể do ngẫu nhiên, chọn mẫu hoặc đo quá sớm | Xem độ bất định, khả năng lặp lại và phạm vi áp dụng |
| Biến mọi tín hiệu thành tính năng | Làm lộ trình phân tán, tăng chi phí mà không rõ giá trị | So sánh cả phương án không xây, sửa trải nghiệm hoặc đổi thông điệp |

## Bài thực hành

Sáu bài độc lập dưới đây dùng dữ liệu giả định và tăng dần từ tính toán đến xử lý ngoại lệ, thiết kế và tổng hợp. Không cần kết quả bài trước để làm bài sau. Không bổ sung số liệu thị trường bên ngoài và không coi mẫu phỏng vấn khám phá là mẫu đại diện.

1. **Đọc đúng mẫu số.** Đầu vào: A có 1.000 người mới đủ cửa sổ, 300 người lịch thay đổi; trong 300 người đó có 90 người điều chỉnh sớm và 120 người duy trì bảy ngày. B có 1.200 người mới đủ cửa sổ, 720 người lịch thay đổi; trong 720 người đó có 360 người điều chỉnh và 288 người duy trì. Đầu ra: viết ba nhận định về cơ cấu, hành vi và kết quả, ghi tử số/mẫu số, chênh lệch điểm phần trăm và giới hạn phạm vi của từng nhận định.
2. **Tách ảnh hưởng cơ cấu.** Đầu vào: A có 700 người lịch ổn định, 300 người lịch thay đổi, tương ứng 420 và 120 người duy trì; B có 480 và 720 người, tương ứng 288 và 288 người duy trì. Tất cả đã đủ bảy ngày. Đầu ra: tính tỷ lệ tổng A/B, tỷ lệ trong từng nhóm và tỷ lệ B nếu giữ trọng số A; giải thích vì sao chưa thể kết luận trải nghiệm của cả hai nhóm kém đi.
3. **Xử lý nguồn dữ liệu không tương đương.** Đầu vào: nhóm lịch thay đổi được báo cáo có điều chỉnh sớm tăng từ 30% lên 50%, nhưng B vừa đổi tên sự kiện; chưa kiểm tra sự kiện mới có tính cả thao tác hệ thống hay không. Cùng lúc có kênh thu hút mới và phản ánh chọn nhầm ngày. Đầu ra: nêu hành động chặn kết luận trước mắt, hai giải thích thay thế cho nhu cầu linh hoạt và cách thu thập bằng chứng phân biệt từng giải thích; ghi điều gì có thể làm bạn giảm niềm tin vào giả thuyết ban đầu.
4. **Thiết kế phỏng vấn không dẫn dắt.** Đầu vào: trong tám người lịch thay đổi được phỏng vấn khám phá, sáu kể về việc phát sinh và hai kể về chọn nhầm ngày; chưa biết cách chọn mẫu có đại diện hay không. Đầu ra: soạn ba câu hỏi về lần điều chỉnh gần nhất, mỗi câu kèm điều muốn quan sát; ghi một kết luận được phép và một kết luận không được phép từ mẫu này. Không hỏi “Bạn có muốn tính năng linh hoạt hơn không?”.
5. **Thiết kế phép thử nhỏ có điều kiện dừng.** Đầu vào: lỗi chọn ngày đã xử lý; nhóm lịch thay đổi có duy trì bảy ngày 40%; đội ngũ chỉ muốn thử thao tác dời việc nhanh, mức cải thiện có ý nghĩa giả định là +5 điểm phần trăm, không chấp nhận lỗi mất công việc. Chưa có lưu lượng hoặc ước lượng biến động để tính quy mô mẫu. Đầu ra: kế hoạch gồm nhóm mục tiêu, đơn vị phân bổ, thay đổi, chỉ số chính và mẫu số, rào chắn, cách chốt quy mô/thời gian, điều kiện không mở rộng. Không tự đặt số ngày hay số người tùy ý.
6. **Viết bản ghi quyết định.** Đầu vào độc lập: tỷ trọng nhóm lịch thay đổi tăng 30% → 60%; tỷ lệ sửa trong nhóm tăng 30% → 50%; duy trì của nhóm giữ 40%; duy trì tổng giảm 54% → 48% nhưng chuẩn hóa theo cơ cấu A vẫn là 54%. Phỏng vấn khám phá tám người cho thấy cả việc phát sinh lẫn nhập nhầm; chưa có thử nghiệm nhân quả. Đầu ra: kết luận tối đa năm câu tách điều đã biết, điều chưa biết, bước tiếp theo, người chịu trách nhiệm và điều kiện xem lại; không đề nghị bỏ kế hoạch tuần cho toàn bộ người dùng.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Cơ cấu:** 300/1.000 = 30% → 720/1.200 = 60%, tăng 30 điểm phần trăm trong tập người mới của sản phẩm. **Hành vi trong nhóm lịch thay đổi:** 90/300 = 30% → 360/720 = 50%, tăng 20 điểm phần trăm. **Kết quả trong nhóm:** 120/300 = 40% → 288/720 = 40%, chênh lệch 0 điểm phần trăm. Phải đổi mẫu số giữa câu cơ cấu và câu trong phân khúc vì chúng trả lời câu hỏi khác nhau; không đổi phạm vi thành toàn thị trường.
2. A: (420 + 120)/1.000 = 54%; B: (288 + 288)/1.200 = 48%. Trong từng nhóm, ổn định đều 60% và thay đổi đều 40%. Giữ trọng số A cho B: 70% × 60% + 30% × 40% = 54%, bằng A. Nhóm có mức duy trì thấp chiếm tỷ trọng lớn hơn làm tỷ lệ tổng giảm; chưa có bằng chứng tỷ lệ trong từng nhóm giảm. Phép chuẩn hóa minh họa ảnh hưởng cơ cấu, không chứng minh mọi yếu tố trải nghiệm hay nguyên nhân đều không đổi.
3. Tạm ngừng diễn giải mức 30% → 50% cho tới khi kiểm tra và đối soát sự kiện cũ/mới: thao tác chủ động, tự động, trùng lặp, mẫu số và cửa sổ phải tương đương. Giải thích thứ nhất là lỗi chọn ngày: quan sát người dùng tạo và sửa kế hoạch, đối chiếu phiên bản/phễu để xem thao tác sửa có ngay sau nhập sai không. Giải thích thứ hai là kênh thu hút mang người có hoàn cảnh khác: so sánh trong từng kênh và cohort đủ cửa sổ, không chỉ số tổng. Nếu sau sửa đo lường mức tăng biến mất, hoặc phần lớn khó khăn quan sát được là nhập nhầm, phải giảm niềm tin vào giả thuyết nhu cầu linh hoạt; hỏi thêm câu xác nhận không phân biệt được các cơ chế này.
4. “Lần gần nhất bạn đổi kế hoạch là lúc nào, trước đó xảy ra chuyện gì?” giúp tìm tác nhân cụ thể. “Bạn đã làm những bước nào để sửa, bước nào mất công nhất?” giúp quan sát trình tự và rào cản, nếu được phép có thể nhờ tái hiện bằng nội dung không nhạy cảm. “Sau khi sửa, kế hoạch có dùng được cho việc cần làm không, bạn còn dùng cách nào khác?” giúp tìm kết quả và giải pháp thay thế. Có thể kết luận hai cơ chế đã xuất hiện trong mẫu khám phá; không thể kết luận 75% toàn thị trường sửa vì việc phát sinh, vì tám người chưa phải mẫu đại diện. Khi tuyển tiếp, tìm cả người không sửa để tránh chỉ nghe một phía.
5. Chọn người dùng mới lịch thay đổi, đủ điều kiện tạo kế hoạch; phân bổ ngẫu nhiên theo người và giữ nguyên nhóm; đối chứng dùng trải nghiệm cũ, nhóm thử chỉ thêm dời việc nhanh. Chỉ số chính là số người quay lại cập nhật ít nhất ba ngày trong bảy ngày tiếp theo chia toàn bộ người đủ điều kiện được phân bổ đã đủ cửa sổ, không chỉ người bấm. Ngưỡng kinh doanh +5 điểm phần trăm tương ứng từ 40% lên 45%. Rào chắn là lỗi mất công việc, nhầm lẫn và gánh nặng hỗ trợ; chốt cách đo và giới hạn trước khi chạy, lỗi mất công việc do thay đổi thì dừng mở rộng. Chốt quy mô/thời gian từ đường cơ sở, lưu lượng, mức tác động và độ chính xác mong muốn, bảo đảm cửa sổ bảy ngày cho cohort cuối. Không mở rộng khi đo lường lỗi, rào chắn vi phạm hoặc dữ liệu chưa phân biệt được cải thiện có ý nghĩa với không cải thiện, dù lượt bấm tăng.
6. Một bản ghi năm câu có thể là: “Trong người dùng mới, tỷ trọng nhóm lịch thay đổi tăng 30% → 60% và tỷ lệ sửa trong nhóm tăng 30% → 50%, nhưng duy trì của nhóm vẫn 40%. Duy trì tổng giảm 54% → 48%, còn khi giữ cơ cấu A thì B vẫn 54%, nên không quy mức giảm tổng cho mọi phân khúc. Chưa biết mức sửa tăng chủ yếu do việc phát sinh, lỗi nhập hay kênh thu hút; mẫu phỏng vấn không đại diện và chưa có bằng chứng nhân quả. PM chịu trách nhiệm phối hợp người phân tích cùng nhóm nghiên cứu xác minh các cơ chế và thử giảm công sức dời việc sau khi xử lý lỗi nhập. Xem lại khi cohort đủ cửa sổ và phép thử đạt kế hoạch quy mô/độ chính xác cùng rào chắn đã chốt; chỉ mở rộng cho nhóm có bằng chứng, chưa bỏ kế hoạch tuần.” Cách ghi này tách quan sát, giới hạn và hành động, không biến phỏng đoán thành cam kết lộ trình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhiều bài báo cùng nhắc một kết quả khảo sát chưa chắc là nhiều bằng chứng độc lập?
2. Tỷ lệ điều chỉnh tăng có nhất thiết phản ánh trải nghiệm tốt lên không? Nêu một cơ chế trái chiều.
3. Chuỗi thời gian và cohort trả lời hai loại câu hỏi khác nhau như thế nào?
4. “Chưa đủ bằng chứng” khác “giả thuyết bị bác bỏ” ở điểm nào và dẫn tới hành động gì?
5. Vì sao một thử nghiệm ngẫu nhiên thành công trong người dùng mới của sản phẩm chưa chứng minh xu hướng của toàn thị trường?
6. Điều gì sai nếu chỉ tính chỉ số chính trên những người đã bấm tính năng mới?
7. Tại sao cần lưu cả ngày xuất bản lẫn kỳ dữ liệu của báo cáo thị trường?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Các bài có thể chép từ cùng khảo sát, cùng mẫu và cùng sai lệch. Cần truy nguồn gốc và phương pháp; số nơi dẫn lại đo độ lan truyền thông tin chứ không tự làm tăng tính độc lập của bằng chứng.
2. Không. Người dùng có thể sửa nhiều do chọn nhầm ngày hoặc thao tác khó hiểu. Phải đối chiếu nguyên nhân, công sức và kết quả đạt được, vì tần suất thao tác không đồng nghĩa giá trị.
3. Chuỗi thời gian cho biết mức tổng thay đổi ở thời điểm lịch nào để đối chiếu chiến dịch/phát hành; cohort so sánh nhóm bắt đầu cùng thời điểm sau cùng độ trưởng thành. Hai góc nhìn bổ sung nhau, không lấy kết quả bảy ngày của nhóm mới so với 30 ngày của nhóm cũ.
4. Chưa đủ bằng chứng là dữ liệu chưa phân biệt được các khả năng liên quan đến quyết định, nên cần giữ kết luận có điều kiện hoặc thiết kế thêm bước học. Bằng chứng phản bác trực tiếp dự đoán của giả thuyết làm giảm niềm tin vào nó và đòi hỏi sửa hoặc bỏ cơ chế đã giả định; không coi một kết quả thiếu độ chính xác là đã bác bỏ chắc chắn.
5. Phân bổ ngẫu nhiên hỗ trợ ước lượng tác động của thay đổi trong tập tham gia, không biến tập đó thành mẫu đại diện thị trường. Người dùng lâu năm, kênh khác hay khách chưa dùng sản phẩm có bối cảnh khác nên cần bằng chứng riêng trước khi suy rộng.
6. Người bấm là tập tự chọn và có thể vốn đã tích cực hoặc gặp vấn đề nhiều hơn. Điều kiện hóa theo hành vi sau phân bổ có thể làm mất tính so sánh của hai nhóm; chỉ số chính phải giữ toàn bộ nhóm đủ điều kiện được phân bổ, còn lượt bấm dùng chẩn đoán.
7. Báo cáo vừa xuất bản có thể mô tả một kỳ cũ nên không phản ánh bối cảnh hiện tại. Giữ cả hai mốc cùng định nghĩa/phạm vi giúp đánh giá độ mới và tránh ghép dữ liệu không tương đương; ngày truy cập hỗ trợ truy nguyên phiên bản đã dùng.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi nghiên cứu nêu rõ nhóm khách hàng, công việc cần làm và quyết định sản phẩm cần hỗ trợ.
- [ ] Mỗi nguồn có xuất xứ, kỳ dữ liệu, ngày xuất bản/truy cập khi phù hợp và giới hạn đại diện.
- [ ] Các nguồn dẫn lại cùng dữ liệu được nhận diện, không tính thành nhiều xác nhận độc lập.
- [ ] Tử số, mẫu số, sự kiện chủ động/tự động, nhận dạng người dùng và cửa sổ quan sát dùng nhất quán giữa các giai đoạn.
- [ ] Cohort chưa đủ cửa sổ bị loại khỏi so sánh kết quả trưởng thành hoặc được báo riêng với giới hạn rõ ràng.
- [ ] Báo cáo có số tuyệt đối, tỷ lệ, điểm phần trăm, cơ cấu và kết quả từng nhóm; tính chuẩn hóa ghi rõ trọng số đường cơ sở.
- [ ] Nhận định tách quan sát khỏi diễn giải, kiểm tra mùa vụ/chiến dịch/lỗi ghi nhận và ít nhất hai giải thích thay thế phù hợp.
- [ ] Phỏng vấn dùng sự kiện thực tế, có sự đồng ý phù hợp và không tiết lộ thông tin nhận dạng; không suy tỷ lệ thị trường từ mẫu khám phá.
- [ ] Giả thuyết nêu bằng chứng có thể làm giảm niềm tin; phép thử ghi chỉ số chính, quy tắc phân bổ, rào chắn và kế hoạch quy mô/thời gian trước khi chạy.
- [ ] Kết luận có phạm vi áp dụng, người phụ trách, điểm xem lại và nhánh không mở rộng khi dữ liệu thiếu hoặc rào chắn bị vi phạm.

## Kết luận

Phân tích xu hướng thị trường có giá trị khi giúp đội ngũ hiểu rõ hơn vấn đề của một nhóm khách hàng và chọn được bước đi có thể kiểm chứng. Hãy bắt đầu từ quyết định cần đưa ra, chuẩn hóa phạm vi và chỉ số, phân biệt thay đổi cơ cấu với thay đổi hành vi, rồi đối chiếu nhiều loại bằng chứng. Một nhận định tốt luôn nói rõ nó áp dụng cho ai, dựa vào đâu, còn chưa biết gì và điều gì sẽ khiến đội ngũ đổi ý.

## Tài liệu tham khảo

- [NIST — NIST/SEMATECH e-Handbook of Statistical Methods](https://www.nist.gov/): Tra cứu sổ tay tại nguồn chính thức, đặc biệt phần phân tích dữ liệu khám phá, chuỗi thời gian và thiết kế thí nghiệm để đọc biến động và chọn cách kiểm chứng.
- [AAPOR — Standards and Ethics, Best Practices for Survey Research](https://aapor.org/): Tra cứu thực hành thiết kế khảo sát, chọn mẫu, công bố phương pháp và giới hạn suy rộng khi nghiên cứu thái độ/hành vi khách hàng.
- [ESOMAR — ICC/ESOMAR International Code](https://esomar.org/): Tra cứu nguyên tắc nghiên cứu thị trường, nghiên cứu xã hội và phân tích dữ liệu, phục vụ kiểm tra trách nhiệm với người tham gia và cách báo cáo trung thực.
- [Google Trends — công cụ và tài liệu hướng dẫn chính thức](https://trends.google.com/): Dùng để tìm hiểu tín hiệu quan tâm tìm kiếm theo chủ đề, thời gian và khu vực; đọc cách công cụ định nghĩa số liệu trước khi đối chiếu với hành vi trong sản phẩm.
