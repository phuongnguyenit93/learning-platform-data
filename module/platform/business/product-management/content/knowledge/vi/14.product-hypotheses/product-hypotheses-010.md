# Phân biệt giả thuyết bị bác bỏ với thử nghiệm không đủ chất lượng

> **Trọng tâm bài học:** Phân biệt bằng chứng chống lại giả thuyết sản phẩm với kết quả chưa phân định hoặc thử nghiệm không đủ chất lượng để kết luận. **Nguyên tắc cốt lõi:** Kiểm tra tính phù hợp và chất lượng phép thử trước, rồi đối chiếu độ bất định với ngưỡng giá trị đã chốt; không dùng kết quả không như mong muốn để suy rộng rằng nhu cầu người dùng không tồn tại.

## Mục tiêu học tập

- Phân loại một hồ sơ thử nghiệm vào bốn trạng thái: được ủng hộ, bị bác bỏ trong phạm vi kiểm tra, chưa phân định hoặc chưa thể kết luận vì chất lượng.
- Viết giả thuyết gồm đối tượng, can thiệp, hành vi kết quả, cửa sổ quan sát và mức cải thiện tối thiểu có ý nghĩa.
- Rà soát chuỗi bằng chứng để xác định lỗi tuyển người, phân nhóm, triển khai, đo lường hoặc phân tích và giới hạn bị ảnh hưởng.
- Đối chiếu khoảng tin cậy với ngưỡng giá trị, phân biệt điểm phần trăm với tăng trưởng tương đối và tránh suy diễn từ riêng p-value.
- Soạn biên bản kết luận có quyết định đầu tư, điều chưa được phép suy rộng, người phụ trách và điều kiện xem xét lại.

Một nhóm sản phẩm chạy thử giao diện mới, thấy tỷ lệ hoàn thành không tăng rồi kết luận: “Người dùng không cần tính năng này”. Một nhóm khác nhận kết quả tương tự nhưng nói: “Chắc thử nghiệm có lỗi”, sau đó tiếp tục đầu tư vào ý tưởng cũ. Cả hai đều có thể sai nếu chưa kiểm tra bằng chứng.

Trong quản lý sản phẩm, kết quả không thuận lợi có thể giúp tiết kiệm nhiều tháng xây dựng. Giá trị đó chỉ có khi nhóm phân biệt được **giả thuyết không đứng vững trước một phép kiểm tra phù hợp** với **phép kiểm tra chưa tạo ra bằng chứng đủ đáng tin hoặc đủ rõ**. Sự phân biệt này ảnh hưởng trực tiếp đến quyết định ưu tiên tính năng, thay đổi định vị, tiếp tục khám phá hay dừng đầu tư.

Bài học tập trung vào cách đưa ra kết luận có giới hạn, giải thích được bằng dữ liệu và dẫn đến một hành động cụ thể. “Bác bỏ” trong bài có nghĩa là không tiếp tục chấp nhận một giả thuyết đã được định nghĩa rõ trong phạm vi thử nghiệm, không phải chứng minh một ý tưởng sai vĩnh viễn trong mọi hoàn cảnh.

## Ba câu hỏi cần tách riêng

Khi đọc kết quả thử nghiệm, hãy trả lời theo thứ tự:

1. **Thử nghiệm có kiểm tra đúng điều nhóm muốn biết không?** Ví dụ, số lần bấm vào bảng giá không trực tiếp trả lời người dùng có sẵn lòng trả tiền hay không.
2. **Bằng chứng có đủ tin cậy và đủ khả năng phân biệt các kết quả quan trọng không?** Cần xem thiết kế, người tham gia, cách triển khai, đo lường và độ bất định.
3. **Nếu hai câu đầu đạt yêu cầu, dữ liệu nói gì về giả thuyết?** Dữ liệu có thể ủng hộ, chống lại hoặc chưa phân định được giả thuyết.

Không nên dùng một nhãn “thành công/thất bại” để trả lời cả ba câu hỏi.

| Trạng thái | Ý nghĩa | Quyết định thường phù hợp |
|---|---|---|
| Giả thuyết được ủng hộ trong phạm vi kiểm tra | Bằng chứng đáng tin phù hợp với dự đoán đã đặt trước | Cân nhắc bước đầu tư tiếp theo, vẫn kiểm tra chi phí và rủi ro |
| Giả thuyết bị bác bỏ trong phạm vi kiểm tra | Phép kiểm tra phù hợp, bằng chứng đủ rõ và không phù hợp với dự đoán cần thiết | Dừng, thay đổi giả thuyết hoặc thu hẹp phạm vi có căn cứ |
| Kết quả chưa đủ rõ | Thiết kế có thể hợp lệ nhưng dữ liệu còn tương thích với những khả năng dẫn đến quyết định khác nhau | Thu thập thêm bằng chứng nếu giá trị học hỏi đáng chi phí |
| Thử nghiệm không đủ chất lượng để kết luận | Có thiếu sót ảnh hưởng đến việc diễn giải, như sai đối tượng hoặc hỏng đo lường | Sửa phép kiểm tra trước khi kết luận về giả thuyết |

Hai trạng thái cuối có thể cùng tồn tại. Một thử nghiệm vừa ít người tham gia, vừa mất sự kiện đo lường sẽ có cả độ bất định lớn lẫn nguy cơ sai lệch. Ngược lại, một thử nghiệm được thực hiện đúng vẫn có thể chưa đủ rõ vì tác động thực nhỏ hoặc lượng người dùng khả dụng thấp.

## Viết giả thuyết sao cho biết thế nào là bị bác bỏ

Giả thuyết “mẫu có sẵn giúp người dùng bắt đầu dễ hơn” quá rộng. Nếu kết quả không thuận lợi, nhóm có thể liên tục đổi nghĩa của “dễ hơn”, đổi đối tượng hoặc đổi thước đo để bảo vệ ý tưởng.

Một giả thuyết có thể kiểm tra cần làm rõ:

- **Đối tượng và hoàn cảnh:** ai đang gặp vấn đề, ở bước nào của hành trình?
- **Can thiệp:** thay đổi cụ thể nào được đưa vào sản phẩm?
- **Cơ chế kỳ vọng:** thay đổi đó tháo gỡ trở ngại nào?
- **Kết quả:** hành vi hay giá trị nào phải thay đổi?
- **Mức thay đổi có ý nghĩa:** cải thiện bao nhiêu mới đáng đầu tư?
- **Phạm vi thời gian và điều kiện áp dụng:** kết quả được đo trong cửa sổ nào, với những giới hạn nào?

### Ví dụ xuyên suốt

Các tình huống và số liệu trong bài đều là minh họa giả lập, không phải dữ liệu của một sản phẩm thực tế.

Một sản phẩm quản lý công việc dành cho nhóm nhỏ có nhiều người đăng ký nhưng không tạo dự án đầu tiên. Nhóm đề xuất giả thuyết:

> Với không gian làm việc mới đủ điều kiện sử dụng, hiển thị bộ mẫu dự án ngay trong bước tạo dự án đầu tiên sẽ tăng tỷ lệ tạo được dự án có ít nhất một công việc trong vòng 24 giờ kể từ lúc phân nhóm thêm ít nhất 5 điểm phần trăm so với luồng hiện tại, do giảm khó khăn khi bắt đầu từ trang trống.

Các định nghĩa đi kèm:

| Thành phần | Quy ước của ví dụ |
|---|---|
| Đơn vị phân nhóm | Không gian làm việc mới; các thành viên trong cùng không gian nhận cùng một phiên bản |
| Đối tượng tính vào phân tích chính | Tất cả không gian làm việc được phân ngẫu nhiên sau khi đạt tiêu chí đủ điều kiện đã chốt |
| Phiên bản đối chứng | Luồng tạo dự án hiện tại |
| Phiên bản can thiệp | Luồng hiện tại có thêm bộ mẫu tại bước tạo dự án |
| Biến kết quả chính | Không gian làm việc có ít nhất một dự án chứa ít nhất một công việc trong 24 giờ sau phân nhóm |
| Tử số | Số không gian làm việc đạt điều kiện kết quả chính |
| Mẫu số | Toàn bộ không gian làm việc thuộc nhóm tương ứng đã có đủ cửa sổ quan sát 24 giờ |
| Mức cải thiện cần thiết | Tăng tuyệt đối ít nhất 5 điểm phần trăm |
| Chỉ số bảo vệ | Chẳng hạn tỷ lệ lỗi tạo dự án và thời gian phản hồi, với giới hạn chấp nhận được chốt trước |

Từ 40% lên 45% là tăng **5 điểm phần trăm**, tương đương tăng tương đối 12,5%. Hai cách nói này không được dùng thay thế nhau trong tiêu chí quyết định.

Ngưỡng 5 điểm phần trăm phải xuất phát từ giá trị dự kiến, chi phí xây dựng và vận hành, cùng cơ hội đầu tư khác. Không chọn ngưỡng sau khi đã thấy kết quả. Việc tính lượng mẫu cần thiết còn phụ thuộc tỷ lệ nền, mức sai số chấp nhận được, khả năng phát hiện tác động và cách phân nhóm; không có một số mẫu chung đúng cho mọi thử nghiệm.

### Phân biệt các giả thuyết nằm trong cùng một ý tưởng

Đề xuất bộ mẫu thường chứa nhiều giả định:

1. Người dùng thực sự bị cản trở bởi trang trống.
2. Bộ mẫu được cung cấp phù hợp với công việc họ cần làm.
3. Người dùng nhìn thấy và hiểu cách dùng bộ mẫu.
4. Dùng bộ mẫu giúp họ tạo dự án có giá trị nhanh hơn.
5. Mức cải thiện đủ lớn để bù chi phí đầu tư.

Một kết quả âm ở giả định thứ năm không tự động bác bỏ giả định thứ nhất. Ngược lại, xác nhận người dùng sợ trang trống không chứng minh bộ mẫu cụ thể sẽ giải quyết được vấn đề đó. Kết luận phải bám vào mắt xích thực sự được kiểm tra.

## Chất lượng thử nghiệm gồm nhiều lớp

Có thể hình dung chuỗi bằng chứng như sau:

```mermaid
flowchart TD
    A["Chốt câu hỏi, đối tượng và ngưỡng giá trị"] --> B["Chọn đúng người và hoàn cảnh"]
    B --> C["Xác minh can thiệp được triển khai đúng"]
    C --> D["Kiểm tra đo lường, phân nhóm và phân tích"]
    D --> E{"Chuỗi bằng chứng đủ chất lượng?"}
    E -->|Không| F["Chưa thể kết luận về giả thuyết"]
    F --> G["Sửa lỗi hoặc khôi phục từ nguồn độc lập đáng tin"]
    E -->|Có| H["Đối chiếu khoảng tin cậy với ngưỡng giá trị"]
    H --> I{"Khoảng ước lượng cho phép kết luận gì?"}
    I -->|Cận trên thấp hơn ngưỡng| J["Bác bỏ mức cải thiện cần thiết trong phạm vi thử"]
    I -->|Còn bao phủ hai phía ngưỡng| K["Chưa phân định được"]
    I -->|Cận dưới vượt ngưỡng| L["Ủng hộ giả thuyết trong phạm vi thử"]
    J --> M["Xem chỉ số bảo vệ, chi phí và quyết định đầu tư"]
    K --> M
    L --> M
```

Một lượng mẫu rất lớn không sửa được việc đo sai hành vi. Một công cụ phân tích chính xác cũng không sửa được việc chỉ tuyển những người thích ý tưởng. Kiểm tra từng lớp giúp xác định đúng giới hạn của kết luận.

### Đúng câu hỏi và đúng phép kiểm tra

Thước đo phải tương ứng với tuyên bố:

- Phỏng vấn có thể làm rõ vấn đề và lý do hành vi, nhưng câu trả lời “tôi sẽ mua” chưa xác nhận doanh thu thực tế.
- Thử nguyên mẫu có thể cho thấy người dùng có hiểu một luồng hay không, nhưng chưa đủ để kết luận họ sẽ quay lại sau nhiều tuần.
- Thử nghiệm A/B có thể ước lượng tác động của một phiên bản cụ thể trong điều kiện được kiểm tra, nhưng không tự giải thích cơ chế tâm lý phía sau tác động.
- Trang giới thiệu có thể đo phản ứng với một thông điệp, nhưng lượng bấm cao không đồng nghĩa sản phẩm sau khi dùng sẽ giữ chân được khách hàng.

Nếu tuyên bố là “người dùng sẵn lòng trả mức giá này”, bằng chứng cần tiến gần đến một lựa chọn có đánh đổi thật và được thực hiện minh bạch. Không chuyển từ ý định trả lời sang kết luận thanh toán mà không nêu khoảng trống bằng chứng.

### Đúng người và đúng hoàn cảnh

Với ví dụ bộ mẫu, thử trên những người đã dùng sản phẩm lâu năm có thể không trả lời được khó khăn của người mới. Tuyển người quen của nhóm cũng dễ tạo phản hồi lịch sự hoặc mức hiểu sản phẩm khác thường.

Hãy kiểm tra tiêu chí tuyển, nguồn tuyển, thiết bị, vai trò người dùng và hoàn cảnh sử dụng. Mẫu không đại diện cho toàn thị trường vẫn có thể hữu ích nếu giả thuyết chỉ nhắm đúng nhóm đó. Vấn đề xuất hiện khi nhóm mở rộng kết luận vượt ngoài phạm vi đã quan sát.

### Can thiệp được triển khai đúng

“Không có tác động” có thể bắt nguồn từ việc nhóm can thiệp không nhận được trải nghiệm đã dự định. Cần xác minh:

- Cờ tính năng có bật đúng phiên bản không?
- Người trong cùng không gian làm việc có nhận trải nghiệm nhất quán không?
- Bộ mẫu có tải thành công trên thiết bị được hỗ trợ không?
- Nhóm đối chứng có vô tình truy cập bộ mẫu qua đường khác không?
- Có thay đổi sản phẩm khác diễn ra đồng thời và phân bổ lệch giữa hai nhóm không?

Tỷ lệ nhìn thấy can thiệp thấp phải được đọc theo câu hỏi nghiên cứu. Nếu do lỗi cấu hình làm bộ mẫu không xuất hiện, thử nghiệm không kiểm tra đúng trải nghiệm dự định. Nếu bộ mẫu được đặt đúng vị trí như thiết kế nhưng người dùng hiếm khi đi tới đó, kết quả có thể phản ánh giới hạn thực sự của phương án phát hành này. Không được tự động bỏ tất cả người chưa nhìn thấy bộ mẫu để tạo ra một kết quả đẹp hơn.

Phân tích chính theo nhóm được phân ban đầu giúp bảo toàn lợi ích của phân nhóm ngẫu nhiên. So sánh riêng “người đã dùng mẫu” với nhóm đối chứng dễ bị sai lệch vì người chủ động dùng mẫu có thể vốn đã có động lực cao hơn. Phân tích theo mức tiếp xúc chỉ nên được dùng theo một thiết kế và cách diễn giải phù hợp, không phải cách cứu kết quả sau khi thử nghiệm kết thúc.

### Đo đúng và đủ

Một sự kiện tên `project_created` chưa chắc phản ánh dự án thực sự được lưu. Nó có thể được gửi khi bấm nút, gửi lặp khi thử lại, hoặc chỉ ghi ở một hệ điều hành.

Với chỉ số chính, cần biết:

- Sự kiện đại diện cho hành vi nào và được ghi ở đâu?
- Có mã nhận diện ổn định để gắn kết quả về đúng đơn vị phân nhóm không?
- Có khử sự kiện trùng, tài khoản thử nội bộ và dữ liệu không hợp lệ theo quy tắc chốt trước không?
- Hai nhóm có cùng cách ghi nhận hay một phiên bản làm thay đổi việc ghi log?
- Dữ liệu đã đến đầy đủ và mọi đơn vị trong mẫu số đã có đủ cửa sổ quan sát chưa?

Không tính một không gian làm việc mới được phân nhóm cách đây một giờ là “không hoàn thành trong 24 giờ”. Cũng không được bỏ các đơn vị mất kết quả mà chưa đánh giá việc thiếu dữ liệu có khác nhau giữa hai nhóm hay không.

### Phân tích phù hợp với thiết kế

Nếu phân nhóm theo không gian làm việc nhưng phân tích từng thành viên như những quan sát độc lập, độ chính xác có thể bị phóng đại. Nếu chỉ nhóm can thiệp gặp nhiều người dùng từ một chiến dịch quảng cáo đặc biệt, so sánh trước-sau đơn giản có thể lẫn tác động của chiến dịch vào tác động của tính năng.

Những tín hiệu cần điều tra gồm tỷ lệ phân nhóm lệch bất thường so với thiết kế, lượng dữ liệu thiếu khác nhau giữa các nhóm, thay đổi định nghĩa chỉ số giữa chừng, hoặc quyết định dừng ngay khi xuất hiện kết quả có lợi. Đây là tín hiệu cần tìm nguyên nhân và đánh giá ảnh hưởng, không phải bằng chứng tự động rằng ý tưởng đúng hay sai. Các kiểm tra tính đầy đủ, trùng lặp, độ trễ và tính nhất quán của dữ liệu được trình bày trong [hướng dẫn chất lượng dữ liệu của Microsoft Research](https://www.microsoft.com/en-us/research/articles/data-quality-fundamental-building-blocks-for-trustworthy-a-b-testing-analysis/).

## Không có ý nghĩa thống kê chưa đủ để bác bỏ giả thuyết

Với hai nhóm có tỷ lệ hoàn thành lần lượt là \(p_T\) và \(p_C\), tác động quan tâm là:

```text
Δ = p_T − p_C
```

Nếu dùng đơn vị phần trăm cho hai tỷ lệ, hiệu số được diễn đạt bằng điểm phần trăm. Nhóm cần phân biệt:

- **Ước lượng tác động:** chênh lệch quan sát được là bao nhiêu?
- **Độ bất định:** dữ liệu còn tương thích với khoảng tác động rộng tới đâu theo phương pháp đã chọn?
- **Ý nghĩa thực tiễn:** tác động nào đủ lớn để thay đổi quyết định đầu tư?

Trong cách tiếp cận kiểm định thông thường, không bác bỏ giả thuyết thống kê “chênh lệch bằng 0” không đồng nghĩa chứng minh chênh lệch bằng 0. Một kết quả `p > 0,05` có thể xuất hiện vì tác động nhỏ, lượng mẫu ít hoặc dữ liệu biến động lớn. Riêng giá trị đó không phân biệt được các khả năng này. [Tuyên bố của ASA về p-value](https://www.amstat.org/asa/files/pdfs/p-valuestatement.pdf) cũng nhấn mạnh rằng một ngưỡng p-value không thay thế được suy luận và quyết định trong bối cảnh thực tế.

Một khác biệt rất nhỏ cũng có thể có ý nghĩa thống kê khi lượng mẫu lớn nhưng không đáng để xây dựng và duy trì tính năng. Vì vậy, ngoài kiểm định, cần xem kích thước tác động, khoảng tin cậy và ngưỡng giá trị đã thống nhất.

### Đọc khoảng tin cậy theo quyết định sản phẩm

Gọi `[L; U]` là khoảng tin cậy của tác động và `m` là mức cải thiện tối thiểu có ý nghĩa. Với ví dụ đang xét, `m = 5 điểm phần trăm`.

| Quan hệ giữa khoảng ước lượng và ngưỡng | Cách diễn giải có giới hạn |
|---|---|
| `U < m` | Dữ liệu chống lại giả thuyết đạt mức cải thiện cần thiết, nếu thử nghiệm hợp lệ và phương pháp được dùng đúng |
| `L < m < U` | Chưa phân định rõ việc tác động có đạt ngưỡng cần thiết hay không |
| `L > m` | Bằng chứng ủng hộ tác động vượt ngưỡng theo tiêu chuẩn này; vẫn phải xem chỉ số bảo vệ và chi phí |
| `U < 0` | Dữ liệu cho thấy tác động giảm chỉ số chính theo phạm vi bất định đang sử dụng |

Các dòng có thể chồng lấp: một tác động âm rõ ràng cũng không đạt ngưỡng cải thiện dương. Bảng này là cách đọc bằng chứng, không phải bộ quy tắc phát hành chung cho mọi tổ chức. Quyết định thực tế còn phụ thuộc mức rủi ro, chi phí sai lầm và mức bằng chứng đã chốt trước. Các trường hợp sát ranh giới cũng không nên bị diễn giải như hai thực tế hoàn toàn khác nhau chỉ vì làm tròn số. Nếu cận trên hoặc cận dưới đúng bằng ngưỡng, chưa áp dụng các điều kiện nghiêm ngặt `U < m` hoặc `L > m`; giữ số chưa làm tròn và dùng quy tắc ranh giới đã chốt trước, thay vì chọn nhãn có lợi sau khi xem dữ liệu.

Khoảng tin cậy 95% trong cách tiếp cận tần suất không có nghĩa là có 95% xác suất tác động cố định nằm trong chính khoảng vừa tính. Mức 95% mô tả độ bao phủ dài hạn của quy trình khi các giả định của nó đúng. Có thể tra cách diễn giải này tại [NIST: What are confidence intervals?](https://www.itl.nist.gov/div898/handbook/prc/section1/prc14.htm). Quan trọng hơn trong thực hành: khoảng tin cậy không tự bao gồm mọi sai lệch do tuyển sai người, đo sai chỉ số hoặc triển khai sai phiên bản.

Nếu nhóm muốn kết luận hai phương án gần như tương đương, cần xác định trước biên tương đương có ý nghĩa và thiết kế phân tích phù hợp. Không thay thế bằng câu “không thấy khác biệt nên coi như giống nhau”.

## Ba kết quả giống nhau ở tiêu đề, khác nhau ở kết luận

Cả ba tình huống dưới đây có thể bị tóm tắt thành “bộ mẫu không thắng”. Tuy nhiên, quyết định sản phẩm phải khác nhau.

### Tình huống A: Thử nghiệm hợp lệ nhưng chưa phân định được

- Đối chứng: 160/400 không gian làm việc hoàn thành, tương đương 40%.
- Can thiệp: 164/400 hoàn thành, tương đương 41%.
- Chênh lệch quan sát: tăng 1 điểm phần trăm.
- Khoảng tin cậy 95% xấp xỉ cho chênh lệch: từ −5,8 đến +7,8 điểm phần trăm.

Khoảng minh họa dùng xấp xỉ chuẩn cho hai tỷ lệ với các đơn vị độc lập. Các tình huống A và B giả định phân nhóm ngẫu nhiên đúng, không có vấn đề đo lường, mỗi không gian là một đơn vị độc lập và mọi đơn vị đã có đủ 24 giờ quan sát. Trong ứng dụng thực tế, phải chọn phương pháp phù hợp với thiết kế và dữ liệu cụ thể.

Dữ liệu ở A còn tương thích cả với tác động âm đáng kể lẫn tác động vượt ngưỡng +5 điểm phần trăm. Không thể nói “bộ mẫu không có giá trị”. Cách kết luận phù hợp là:

> Chưa đủ bằng chứng để phân định tác động của bộ mẫu có đạt mức cải thiện cần thiết hay không. Ước lượng hiện tại là +1 điểm phần trăm, nhưng độ bất định còn lớn.

Có tiếp tục hay không là câu hỏi về giá trị của thông tin bổ sung. Nếu lưu lượng đủ và quyết định đầu tư lớn, thu thập thêm theo kế hoạch có thể hợp lý. Nếu chi phí học tiếp quá cao, nhóm có thể dừng đầu tư, nhưng phải ghi lý do là giới hạn nguồn lực và bằng chứng chưa rõ, không phải giả thuyết đã được chứng minh sai.

### Tình huống B: Đủ rõ để bác bỏ mức cải thiện cần thiết

- Đối chứng: 1.600/4.000 không gian làm việc hoàn thành, tương đương 40%.
- Can thiệp: 1.612/4.000 hoàn thành, tương đương 40,3%.
- Chênh lệch quan sát: tăng 0,3 điểm phần trăm.
- Khoảng tin cậy 95% xấp xỉ: từ −1,8 đến +2,4 điểm phần trăm.

Cận trên thấp hơn ngưỡng +5 điểm phần trăm. Với các điều kiện chất lượng và phương pháp đã nêu, dữ liệu không ủng hộ mức cải thiện mà giả thuyết sản phẩm cần đạt.

Cách kết luận phù hợp:

> Bác bỏ giả thuyết rằng bộ mẫu hiện tại tăng tỷ lệ tạo dự án đầu tiên ít nhất 5 điểm phần trăm trong nhóm và cửa sổ quan sát đã kiểm tra. Dữ liệu chưa khẳng định tác động bằng 0, nhưng chống lại mức cải thiện đủ lớn để biện minh cho khoản đầu tư đã dự kiến.

Không nên sửa câu này thành “người dùng không cần hướng dẫn bắt đầu”. Thử nghiệm chỉ kiểm tra bộ mẫu cụ thể, trong một luồng cụ thể và với một kết quả cụ thể.

### Tình huống C: Kết quả bị hỏng bởi đo lường khác nhau

Bảng điều khiển hiển thị tỷ lệ hoàn thành ở can thiệp thấp hơn đối chứng. Khi kiểm tra, nhóm thấy phiên bản can thiệp chỉ gửi sự kiện hoàn thành với dự án tạo thủ công; dự án tạo từ bộ mẫu vẫn được lưu thành công nhưng không được ghi sự kiện tương ứng.

Đây là sai lệch đo lường liên quan trực tiếp đến can thiệp. Không được dùng bảng tỷ lệ đó để bác bỏ giả thuyết. Cũng không được khẳng định rằng sửa log xong chắc chắn bộ mẫu sẽ thắng.

Hành động phù hợp:

1. Xác nhận phạm vi và thời gian tồn tại của lỗi.
2. Kiểm tra có nguồn dữ liệu độc lập, đầy đủ và so sánh được giữa hai nhóm để khôi phục biến kết quả hay không.
3. Chỉ khôi phục nếu có căn cứ, lưu rõ quy tắc và giới hạn; không tự điền các kết quả thiếu bằng giả định có lợi.
4. Nếu không thể khôi phục đáng tin, sửa đo lường và chạy một phép kiểm tra mới với kế hoạch rõ ràng.

Kết luận của C là “chưa thể đánh giá giả thuyết bằng kết quả chính hiện tại”, không phải “giả thuyết sai” và cũng không phải “giả thuyết vẫn đúng”.

## Bác bỏ ở đúng cấp độ của bằng chứng

Một nhóm sản phẩm thường cần lựa chọn giữa thay thông điệp, sửa giải pháp, đổi phân khúc hoặc xem lại vấn đề gốc. Muốn chọn đúng, hãy xác định cấp độ nào đã được kiểm tra.

| Bằng chứng quan sát | Có thể kết luận | Chưa thể kết luận chỉ từ bằng chứng này |
|---|---|---|
| Người tham gia không tìm thấy nút mở bộ mẫu trong nguyên mẫu | Cách đặt và trình bày điểm vào có vấn đề với những người được quan sát | Người dùng không cần bộ mẫu |
| Người dùng thấy và hiểu bộ mẫu nhưng phần lớn không tìm được mẫu phù hợp | Bộ mẫu hiện tại không khớp nhu cầu của nhóm đã kiểm tra | Mọi hình thức hỗ trợ khởi tạo đều vô ích |
| Thử nghiệm hợp lệ cho thấy mức tăng không đạt ngưỡng cần thiết | Giả thuyết giá trị của phương án hiện tại không đạt tiêu chí đã đặt | Toàn bộ thị trường không có vấn đề khởi tạo |
| Người dùng tạo dự án nhiều hơn nhưng không tăng sử dụng tiếp theo | Hành vi ban đầu cải thiện; liên hệ với giá trị dài hạn chưa được xác nhận | Sản phẩm đã cải thiện giữ chân hoặc doanh thu |

Một kết quả có thể ủng hộ cơ chế nhưng bác bỏ bài toán kinh tế. Chẳng hạn, người dùng hoàn thành nhanh hơn một chút nhưng chi phí duy trì hàng trăm bộ mẫu cao hơn giá trị tạo ra. Ngược lại, nếu cơ chế chưa được quan sát trực tiếp, không nên viết nguyên nhân như thể nó đã được xác nhận chỉ vì chỉ số cuối tăng.

## Kiểm tra chất lượng mà không biến thành cách bảo vệ ý tưởng

Nhóm dễ tìm lỗi thiết kế sau khi thấy kết quả âm, trong khi bỏ qua chính lỗi đó nếu kết quả dương. Cách làm này khiến bằng chứng mất tính nhất quán.

### Chuẩn chất lượng nên được chốt trước

Trước khi chạy, cần có một bản ghi ngắn về:

- Câu hỏi và giả thuyết đang kiểm tra.
- Chỉ số chính, chỉ số bảo vệ và định nghĩa tính toán.
- Đối tượng, đơn vị phân nhóm, cách tuyển hoặc phân nhóm.
- Can thiệp thực tế và cách xác minh can thiệp hoạt động.
- Quy mô, thời lượng, cửa sổ quan sát và quy tắc dừng phù hợp với phương pháp.
- Các điều kiện khiến dữ liệu không thể dùng cho kết luận chính.
- Tiêu chí ra quyết định và những phân tích phân khúc đã có lý do từ trước.

Áp dụng cùng tiêu chuẩn này cho kết quả thuận lợi lẫn bất lợi. Không nhất thiết mọi sai sót nhỏ đều vô hiệu hóa toàn bộ thử nghiệm. Cần ghi sai sót ảnh hưởng đến kết luận nào, phạm vi nào và theo hướng nào nếu biết được.

### Khi phát hiện lỗi sau khi chạy

Dùng bốn câu hỏi:

1. **Có bằng chứng trực tiếp cho lỗi không?** Ví dụ log cho thấy cấu hình sai đáng tin hơn suy đoán “người dùng chắc chưa hiểu”.
2. **Lỗi tác động vào mắt xích nào?** Tuyển người, phân nhóm, tiếp xúc, đo kết quả hay phân tích?
3. **Lỗi có thể làm thay đổi kết luận quyết định không?** Nếu chưa đánh giá được, phải giữ giới hạn đó trong báo cáo.
4. **Có cách xử lý không dựa vào việc chọn kết quả có lợi không?** Khôi phục từ dữ liệu độc lập có thể hợp lý; tùy ý bỏ những ngày có tỷ lệ thấp thì không.

Các phân tích độ nhạy có thể giúp đánh giá kết luận có thay đổi dưới những giả định khác nhau hay không. Chúng không làm biến mất dữ liệu bị thiếu hoặc biến thử nghiệm sai thiết kế thành bằng chứng chắc chắn.

## Lỗi thường gặp và cách sửa

### Lỗi 1: Đổi thước đo để có kết quả đẹp

**Biểu hiện:** Nhóm đặt tỷ lệ tạo dự án là chỉ số chính, nhưng khi chỉ số đó không tăng lại tuyên bố thành công vì số lần mở trang mẫu tăng. **Hệ quả:** Số lần mở có thể giúp giải thích hành vi, nhưng không thay thế kết quả chính đã thống nhất.

**Cách sửa:** Nếu một chỉ số mới gợi ra cơ chế khác, hãy ghi là phát hiện khám phá và viết giả thuyết mới. Không sửa quá khứ để biến thử nghiệm cũ thành phép xác nhận.

### Lỗi 2: Tìm một phân khúc thắng sau khi xem rất nhiều phân khúc

**Biểu hiện và nguyên nhân:** Sau khi thử nhiều cách cắt dữ liệu, có thể xuất hiện một nhóm nhỏ có kết quả đẹp do biến động ngẫu nhiên. **Hệ quả:** Kết quả tổng thể không đạt ngưỡng không tự động trở thành thành công vì tìm được nhóm đó.

**Cách sửa:** Một khác biệt giữa phân khúc có thể đáng khám phá nếu có cơ chế hợp lý, số liệu đủ tin cậy và cách phân tích phù hợp. Hãy phân biệt phân tích đã dự kiến với phân tích nảy sinh sau khi nhìn kết quả; cần kiểm tra lại trước khi dùng làm cơ sở cho một quyết định lớn. Việc một nhóm “có ý nghĩa thống kê” còn nhóm khác “không có” cũng chưa chứng minh hai nhóm phản ứng khác nhau.

### Lỗi 3: Xem kết quả mỗi ngày và dừng khi vừa đạt mong muốn

**Biểu hiện và hệ quả:** Nếu phương pháp giả định một thời điểm phân tích cố định, việc liên tục kiểm tra rồi dừng ở thời điểm thuận lợi có thể làm sai mức rủi ro kết luận mà nhóm tưởng mình đang kiểm soát. **Cách sửa:** Có thể theo dõi vận hành để phát hiện lỗi hoặc nguy cơ gây hại, nhưng quy tắc suy luận và dừng vì hiệu quả phải phù hợp với thiết kế. Muốn dùng phân tích tuần tự thì cần chuẩn bị phương pháp tương ứng, không tự coi mọi lần nhìn dữ liệu đều độc lập.

### Lỗi 4: Dùng khảo sát hài lòng để phủ nhận hành vi

**Biểu hiện:** Người tham gia có thể khen bộ mẫu nhưng không sử dụng; nhóm dùng lời khen để tuyên bố thử nghiệm hành vi đã thành công. **Hệ quả:** Ý kiến đó hữu ích để tìm hiểu cảm nhận, song không đủ để phủ nhận kết quả hành vi đáng tin. Ngược lại, tỷ lệ sử dụng tăng cũng không khiến các khó khăn mà người dùng phản ánh trở nên không quan trọng. **Cách sửa:** Tách kết luận về cảm nhận khỏi kết luận về hành vi; ghi lời khen như dữ liệu giải thích, không thay chỉ số chính. Hai nguồn bằng chứng trả lời các phần khác nhau của câu hỏi.

### Lỗi 5: Chạy lại cùng thử nghiệm cho đến khi thắng

**Biểu hiện:** Nhóm chạy lại nguyên trạng, bỏ qua các lần âm rồi chỉ giữ lần thắng. Lặp lại có giá trị khi kiểm tra khả năng tái hiện hoặc khi đã sửa một vấn đề cụ thể. **Hệ quả:** Lặp vô hạn rồi chỉ báo cáo lần thuận lợi tạo ra thiên lệch chọn lọc. **Cách sửa:** Mỗi lần thử mới cần ghi điều gì thay đổi, vì sao thay đổi và kết quả sẽ ảnh hưởng quyết định như thế nào. Giữ cả lịch sử kết quả âm và kết quả chưa rõ.

### Lỗi 6: Đánh đồng quyết định dừng với sự thật đã được chứng minh

**Biểu hiện:** Hồ sơ ghi “giả thuyết sai” trong khi lý do thực tế là hết ngân sách hoặc có ưu tiên khác. Doanh nghiệp có thể dừng một ý tưởng vì thiếu nguồn lực hoặc có cơ hội tốt hơn, ngay cả khi kết quả chưa phân định. **Hệ quả:** Đó là quyết định phân bổ nguồn lực hợp lệ nhưng nhãn sai khiến kiến thức sản phẩm bị sai lệch. **Cách sửa:** Hãy ghi chính xác lý do để đội khác không đọc hồ sơ rồi hiểu rằng nhu cầu đã bị bác bỏ chắc chắn.

## Chọn bước tiếp theo từ loại bất định còn lại

Không phải mọi kết quả chưa rõ đều cần thêm người dùng. Chọn bước tiếp theo theo nguyên nhân:

| Vấn đề còn lại | Bước tiếp theo có ích | Cách làm ít giá trị |
|---|---|---|
| Chưa rõ người dùng thực sự gặp trở ngại gì | Quan sát công việc thực tế hoặc phỏng vấn theo một câu hỏi nghiên cứu cụ thể | Tiếp tục A/B hai giao diện dựa trên cùng giả định chưa kiểm tra |
| Can thiệp không được triển khai đúng | Sửa cấu hình hoặc trải nghiệm, kiểm tra vận hành rồi thử lại | Tăng lượng mẫu cho phiên bản đang hỏng |
| Đo lường không so sánh được | Chuẩn hóa sự kiện và xác minh dữ liệu | Phân tích thống kê phức tạp hơn trên cùng dữ liệu sai |
| Phép kiểm tra hợp lệ nhưng khoảng ước lượng quá rộng | Cân nhắc tăng lượng quan sát theo kế hoạch hoặc chọn thiết kế phù hợp hơn | Tuyên bố không có tác động chỉ từ ước lượng gần 0 |
| Đủ bằng chứng chống lại mức cải thiện cần thiết | Dừng phương án hoặc xây giả thuyết mới có lý do | Chạy lại nguyên trạng chỉ vì không thích kết quả |
| Chỉ số chính tốt nhưng chỉ số bảo vệ vượt giới hạn | Điều tra đánh đổi, giảm rủi ro rồi đánh giá lại | Phát hành rộng chỉ vì chỉ số chính tăng |

Trước khi dành thêm nguồn lực, hỏi: “Thông tin mới nào có thể làm thay đổi quyết định?” Nếu dù kết quả tiếp theo tốt hay xấu nhóm vẫn chọn cùng một hành động, phép kiểm tra bổ sung có thể không phải ưu tiên lúc này.

Đối với quyết định khó đảo ngược hoặc có hậu quả lớn, tiêu chuẩn bằng chứng thường cần chặt hơn một thay đổi nhỏ có thể hoàn tác nhanh. Tuy vậy, khả năng hoàn tác không cho phép bỏ qua các rủi ro đối với người dùng hoặc dùng dữ liệu không đáng tin để tuyên bố thành công.

## Ghi kết luận để đội sản phẩm có thể sử dụng

Một kết luận hữu ích cần chứa cả điều đã học và giới hạn của nó. Có thể dùng mẫu sau trong hồ sơ thử nghiệm:

```text
Giả thuyết đã kiểm tra:
Đối tượng, hoàn cảnh và phiên bản can thiệp:
Chỉ số chính, cửa sổ quan sát, ngưỡng giá trị:

Tính phù hợp của phép kiểm tra:
Chất lượng phân nhóm/tuyển người, triển khai và đo lường:
Các sai lệch hoặc giới hạn còn lại:

Kết quả và độ bất định:
Chỉ số bảo vệ:

Phân loại:
[ ] Được ủng hộ trong phạm vi kiểm tra
[ ] Bị bác bỏ trong phạm vi kiểm tra
[ ] Chưa phân định được
[ ] Chưa thể kết luận vì chất lượng thử nghiệm

Kết luận được phép rút ra:
Điều chưa được phép suy rộng:
Quyết định hiện tại và lý do:
Bước tiếp theo, người phụ trách và điều kiện xem xét lại:
```

Các nhãn có thể cần chú thích nếu thử nghiệm vừa có vấn đề chất lượng vừa còn độ bất định lớn. Không để một ô được đánh dấu che mất phần giải thích.

Ví dụ ghi ngắn cho tình huống B:

> Thử nghiệm với không gian làm việc mới cho thấy mức tăng 0,3 điểm phần trăm; khoảng tin cậy 95% xấp xỉ từ −1,8 đến +2,4 điểm phần trăm. Không phát hiện vấn đề ở các kiểm tra chất lượng đã thực hiện. Kết quả chống lại giả thuyết bộ mẫu hiện tại tạo mức tăng tối thiểu 5 điểm phần trăm trong 24 giờ. Dừng mở rộng phương án hiện tại theo tiêu chí giá trị đã đặt. Chưa kết luận rằng người mới không gặp khó khăn khi bắt đầu từ trang trống.

Trong báo cáo thực tế, phải bổ sung kết quả chỉ số bảo vệ trước khi quyết định phát hành. Không điền “đạt” nếu chưa đo hoặc chưa có đủ cửa sổ quan sát.

## Sản phẩm mẫu: Biên bản quyết định cho thử nghiệm bộ mẫu

### Bối cảnh và dữ kiện đầu vào

Đây là phần hoàn thiện hồ sơ của **tình huống B**, không cộng dữ liệu của A hoặc C. Nhóm phải quyết định có đầu tư mở rộng thư viện mẫu cho không gian làm việc mới hay không. Can thiệp, đối tượng, chỉ số và ngưỡng +5 điểm phần trăm giữ nguyên như giả thuyết xuyên suốt; kết quả là 1.600/4.000 ở đối chứng và 1.612/4.000 ở can thiệp, với khoảng tin cậy xấp xỉ đã nêu.

Bổ sung các giả định minh họa đã được chốt trước cho hồ sơ này: phân ngẫu nhiên 1:1 theo không gian làm việc, phân tích ở thời điểm cố định sau khi đạt 4.000 đơn vị đủ 24 giờ mỗi nhánh. Nhóm theo dõi lỗi tạo dự án trên toàn bộ lượt yêu cầu của mỗi nhánh và p95 thời gian phản hồi trong cùng giai đoạn. Ngưỡng vận hành là tỷ lệ lỗi quan sát không quá 1% và p95 không quá 1.000 ms ở mỗi nhánh; đây là chốt an toàn vận hành, không phải phép chứng minh hai nhánh tương đương về rủi ro dài hạn.

Hồ sơ kiểm tra giả lập ghi nhận: thông tin phân nhóm đầy đủ cho 8.000 đơn vị, mỗi đơn vị chỉ thuộc một nhánh, không có bản ghi phân nhóm trùng; bộ mẫu được bật đúng cấu hình; đối soát kết quả lưu với sự kiện hoàn thành không phát hiện mất ghi nhận khác nhau giữa hai nhánh. Mỗi không gian là một đơn vị độc lập trong ví dụ. Chỉ số bảo vệ quan sát: đối chứng có 20 lỗi/5.000 lượt yêu cầu và p95 600 ms; can thiệp có 30 lỗi/5.000 lượt yêu cầu và p95 620 ms. Không dùng 5.000 lượt yêu cầu làm mẫu số cho tỷ lệ hoàn thành theo không gian làm việc.

### Đầu ra hoàn chỉnh: Biên bản có thể đưa vào kho học hỏi

| Trường hồ sơ | Nội dung đã điền |
|---|---|
| Giả thuyết được đánh giá | Bộ mẫu hiện tại giúp không gian làm việc mới tăng tỷ lệ có dự án chứa ít nhất một công việc trong 24 giờ thêm ít nhất 5 điểm phần trăm so với luồng hiện tại |
| Phạm vi và phương pháp | Không gian làm việc mới đủ điều kiện; phân ngẫu nhiên 1:1; phân tích theo nhóm được phân ban đầu; hai tỷ lệ độc lập; đọc ở mốc cố định đã chốt |
| Kiểm tra chất lượng | Các kiểm tra phân nhóm, triển khai, cửa sổ quan sát và đối soát kết quả nêu trên đều đạt; không phát hiện sai lệch có thể làm hỏng kết luận chính trong phạm vi đã kiểm tra |
| Kết quả chính | Đối chứng 40%; can thiệp 40,3%; chênh lệch +0,3 điểm phần trăm; khoảng tin cậy 95% xấp xỉ [−1,8; +2,4] điểm phần trăm |
| Chỉ số bảo vệ | Lỗi quan sát: 0,4% và 0,6%, đều không vượt 1%; p95: 600 ms và 620 ms, đều không vượt 1.000 ms; không có tín hiệu vượt chốt vận hành trong giai đoạn đo |
| Phân loại bằng chứng | Bác bỏ mức cải thiện tối thiểu +5 điểm phần trăm của giả thuyết hiện tại trong phạm vi thử, do cận trên +2,4 thấp hơn +5 |
| Quyết định đầu tư | Không mở rộng thư viện mẫu theo đề xuất hiện tại; đưa công sức mở rộng về danh sách cơ hội cần ưu tiên lại |
| Điều chưa được phép suy rộng | Chưa chứng minh tác động bằng 0; chưa bác bỏ vấn đề trang trống; chưa kết luận về giữ chân, doanh thu, phân khúc khác hoặc giải pháp khởi tạo khác |
| Người chịu trách nhiệm | PM cập nhật quyết định trong phiên rà soát ưu tiên tiếp theo; nhà phân tích lưu định nghĩa chỉ số, truy vấn và kết quả kiểm tra chất lượng; trưởng nhóm kỹ thuật quản lý cấu hình dừng mở rộng |
| Điều kiện xem xét lại | Chỉ mở đề xuất thử mới nếu có bằng chứng mới về trở ngại cụ thể hoặc một can thiệp khác có cơ chế rõ; viết lại kế hoạch trước khi chạy, không chạy lại nguyên trạng để tìm kết quả thắng |

Các tiêu chí chấp nhận của biên bản giúp người khác kiểm tra quyết định mà không phụ thuộc người trình bày:

| Mã | Given | When | Then |
|---|---|---|---|
| AC-01 | Chất lượng đạt, ngưỡng +5 đã chốt, cận trên +2,4 | PM ghi kết luận chính | Ghi bác bỏ mức tăng cần thiết trong phạm vi thử; không ghi “không có nhu cầu” |
| AC-02 | Chỉ số bảo vệ quan sát không vượt chốt vận hành | Nhóm xem quyết định mở rộng | Không coi việc đạt chốt bảo vệ là lý do phát hành khi giả thuyết giá trị không đạt |
| AC-03 | Một lỗi đo lường chỉ ở nhánh can thiệp được xác nhận sau báo cáo | Nhà phân tích không có nguồn độc lập đủ tin cậy để khôi phục | Đánh dấu kết luận hiệu quả cũ không còn dùng được, thông báo điều chỉnh hồ sơ và sửa đo lường trước lần thử mới |
| AC-04 | Lãnh đạo dừng vì thiếu nguồn lực trong khi khoảng ước lượng vẫn bao phủ ngưỡng | PM ghi lý do dừng | Tách nhãn “chưa phân định” khỏi quyết định “dừng đầu tư”; không tái phân loại thành bác bỏ |

### Vì sao chọn thiết kế này?

1. **Cố định đúng đơn vị:** tỷ lệ kết quả dùng không gian làm việc, còn lỗi vận hành dùng lượt yêu cầu. Tách mẫu số ngăn việc vô tình xem nhiều hành động của cùng người dùng như nhiều bằng chứng độc lập cho kết quả chính.
2. **Đánh giá chất lượng trước hiệu quả:** phần đối soát và cửa sổ 24 giờ phải hoàn tất trước khi đọc cận trên. Cách này ngăn nhóm dùng thống kê chính xác trên dữ liệu thiếu hoặc dùng lý do chất lượng chỉ khi kết quả xấu.
3. **Gắn kết luận với mức giá trị:** +0,3 điểm phần trăm chưa đủ quyết định nếu đứng một mình; so cận trên +2,4 với yêu cầu +5 trả lời đúng câu hỏi đầu tư, không đòi phải chứng minh tác động bằng 0.
4. **Tách học hỏi, an toàn và ưu tiên:** đạt chốt vận hành chỉ nói chưa thấy vi phạm các chốt đó trong kỳ đo. Biên bản vẫn phải lưu giới hạn suy rộng và người xử lý để quyết định dừng không bị hiểu nhầm là phủ nhận mọi nhu cầu khởi tạo.

### Nhánh ngoại lệ và ranh giới

Nếu sau đó xác nhận sự kiện hoàn thành của dự án từ bộ mẫu bị mất riêng ở can thiệp và không có nguồn khôi phục đáng tin, áp dụng AC-03: giữ dấu vết biên bản cũ nhưng đánh dấu kết luận hiệu quả không còn dùng được. Kết luận mới là **chưa thể đánh giá giả thuyết vì chất lượng đo lường**, không phải tự chuyển thành “bộ mẫu có tác dụng”. Nhóm sửa log, xác minh luồng lưu dự án đầu-cuối rồi viết kế hoạch thử mới.

Nếu chỉ có vấn đề làm tròn khiến cận trên hiển thị đúng +5, dùng giá trị chưa làm tròn và quy tắc ranh giới đã định; nếu vẫn bằng ngưỡng thì chưa thỏa điều kiện nghiêm ngặt để loại trừ mức +5. Không chọn cách làm tròn theo kết quả mong muốn.

## Bài thực hành

Các bài độc lập, không cộng dồn mẫu hay chuyển kết luận giữa các ca. Với bài 1–4, ngưỡng cải thiện tối thiểu đã chốt là **+4 điểm phần trăm**. Các dữ kiện dưới đây đều giả lập. Độ khó đi từ đọc bằng chứng tới lỗi chất lượng, phân tích khám phá và thiết kế phép kiểm tra thay thế.

### Bài 1: Đọc bằng chứng chống lại ngưỡng giá trị

**Đầu vào:** Ứng dụng lập kế hoạch đo tỷ lệ người mới hoàn thành kế hoạch tuần đầu. Thử nghiệm triển khai đúng, đo lường được xác minh và phân tích phù hợp. Chênh lệch là +0,5 điểm phần trăm; khoảng tin cậy 95% từ −0,5 đến +1,5 điểm phần trăm.

**Đầu ra:** Viết bốn dòng: có thể bác bỏ giả thuyết đạt ngưỡng hay chưa; vấn đề thuộc giả thuyết/độ rõ/chất lượng; một bước tiếp theo; một câu kết luận không suy rộng ra toàn bộ nhu cầu lập kế hoạch.

### Bài 2: Phân biệt chưa rõ với không có tác động

**Đầu vào:** Một thử nghiệm khác của cùng loại ứng dụng được triển khai đúng, không phát hiện lỗi đo lường và phân tích phù hợp. Chênh lệch +2 điểm phần trăm; khoảng tin cậy 95% [−4; +8] điểm phần trăm. Quyết định đầu tư lớn, nhóm chưa đánh giá chi phí thu thêm dữ liệu.

**Đầu ra:** Viết bốn dòng như bài 1, đồng thời nêu thông tin cần có trước khi quyết định thu thêm dữ liệu. Không tự đề xuất một cỡ mẫu nếu chưa có cơ sở tính.

### Bài 3: Xử lý ngoại lệ mất dữ liệu

**Đầu vào:** Bảng điều khiển cho thấy can thiệp giảm tỷ lệ hoàn thành. Một lỗi chỉ ở phiên bản can thiệp làm mất sự kiện hoàn thành; không có nguồn dữ liệu khác đủ tin cậy để khôi phục kết quả.

**Đầu ra:** Viết bốn dòng như bài 1 và quy trình ba bước để xử lý hồ sơ, sửa lỗi và xác minh trước lần thử tiếp theo. Nêu rõ tại sao không được điền các kết quả thiếu là thành công hoặc thất bại.

### Bài 4: Đánh giá một phân khúc được tìm sau thử nghiệm

**Đầu vào:** Kết quả tổng thể không đạt tiêu chí. Nhóm xem 30 phân khúc rồi tìm được nhóm nhỏ tăng +9 điểm phần trăm. Trước đó chưa dự đoán phân khúc này, chưa đánh giá độ bất định và chưa xử lý việc xem nhiều phân khúc. Không có thêm thông tin về khoảng ước lượng của kết quả tổng thể.

**Đầu ra:** Viết bốn dòng như bài 1, phân biệt điều có thể nói về tổng thể với phân khúc; đề xuất hai điều kiện trước khi xác nhận giả thuyết riêng cho phân khúc. Không suy ra “tổng thể bị bác bỏ” chỉ từ cụm “không đạt tiêu chí”.

### Bài 5: Thiết kế phép kiểm tra thay thế

**Đầu vào:** Nghiên cứu nguyên mẫu có điều phối ghi nhận phần lớn người tham gia hoàn thành luồng sau khi người điều phối chỉ vị trí nút. Nhóm định kết luận người dùng mới có thể tự hoàn thành luồng trong sản phẩm thật. Nghiên cứu không ghi riêng các lượt hoàn thành tự lực và được trợ giúp.

**Đầu ra:** Nêu có đủ căn cứ kết luận về tự hoàn thành hay không, phân loại lỗ hổng và viết một câu kết luận hợp lệ. Sau đó thiết kế phép kiểm tra thay thế gồm: đúng đối tượng, điều kiện không gợi ý, định nghĩa thành công và thời gian đo, cách ghi hỗ trợ/thất bại, giới hạn suy rộng và bước đầu tư tiếp theo. Mọi tiêu chí định lượng mới phải được ghi là đề xuất chốt trước, không phải dữ kiện đã có.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Có thể bác bỏ mức tăng tối thiểu +4 trong phạm vi thử vì cận trên +1,5 thấp hơn +4, với các điều kiện chất lượng và phân tích đã cho. Vấn đề là phương án hiện tại không đạt mức giá trị cần thiết, không phải độ bất định bao phủ ngưỡng hay lỗi chất lượng. Bước tiếp theo là dừng mở rộng phương án theo tiêu chí giá trị hoặc xây giả thuyết mới có căn cứ. Câu kết luận: “Dữ liệu chống lại giả thuyết phương án này tăng tỷ lệ hoàn thành ít nhất 4 điểm phần trăm ở nhóm đã thử; chưa khẳng định tác động bằng 0 hoặc không tồn tại nhu cầu lập kế hoạch.”

**Bài 2.** Chưa bác bỏ được mức +4 vì khoảng [−4; +8] còn bao phủ cả tác động âm lẫn mức tăng vượt +4. Đây là kết quả chưa phân định của một phép thử phù hợp theo dữ kiện, không phải bằng chứng đo lường hỏng. Bước tiếp theo là đánh giá giá trị thông tin bổ sung: chi phí và thời gian thu thập, lưu lượng khả dụng, rủi ro chậm quyết định và khả năng kết quả mới làm đổi lựa chọn. Câu kết luận: “Ước lượng +2 điểm phần trăm chưa đủ rõ để phân định mức tăng tối thiểu +4; chỉ thu thêm theo kế hoạch phù hợp nếu việc học thêm đáng chi phí.” Không chọn mẫu bằng cách thu tới khi có p-value thuận lợi.

**Bài 3.** Chưa thể bác bỏ giả thuyết bằng tỷ lệ đang hiển thị. Lỗ hổng là chất lượng đo lường khác nhau giữa hai nhánh; mức giảm có thể do dữ liệu bị mất. Ba bước: (1) đánh dấu hồ sơ chưa thể kết luận và ghi phạm vi lỗi; (2) sửa ghi nhận cả đường tạo thủ công lẫn tạo từ mẫu; (3) đối soát kết quả đã lưu với sự kiện ở cả hai nhánh, kiểm tra mã đơn vị/cửa sổ quan sát rồi chốt kế hoạch thử mới. Điền tất cả dữ liệu thiếu là thành công hoặc thất bại đều áp đặt một kết quả chưa được quan sát và có thể gây sai lệch giữa nhóm. Câu kết luận: “Chưa thể đánh giá hiệu quả bằng biến kết quả hiện tại do mất sự kiện riêng ở can thiệp; cần đo lường được xác minh trước phép thử mới.” Sửa log không bảo đảm giả thuyết sẽ được ủng hộ.

**Bài 4.** Chưa đủ dữ kiện để nói tổng thể bị bác bỏ hay chỉ chưa phân định; cần khoảng ước lượng và kiểm tra chất lượng tổng thể. Riêng mức +9 của nhóm nhỏ là phát hiện khám phá, chưa phải xác nhận do tìm sau 30 lần cắt và chưa biết độ bất định. Bước tiếp theo: kiểm tra độ tin cậy của dữ liệu và cơ chế có thể giải thích sự khác biệt, không thay kết luận chính bằng nhóm thắng. Hai điều kiện xác nhận là: (1) viết trước giả thuyết phân khúc, đối tượng, thước đo, ngưỡng và kế hoạch xử lý nhiều so sánh phù hợp; (2) kiểm tra trên dữ liệu mới với thiết kế và độ chính xác đủ cho quyết định. Câu kết luận: “Mức tăng ở phân khúc là tín hiệu khám phá cần kiểm tra lại; dữ liệu được cung cấp chưa đủ để xác nhận phân khúc hoặc phân loại dứt khoát kết quả tổng thể.”

**Bài 5.** Chưa có căn cứ kết luận người mới tự hoàn thành; sự trợ giúp làm thay đổi điều kiện sử dụng và dữ liệu không tách kết quả tự lực. Câu kết luận hợp lệ: “Người tham gia có thể hoàn thành khi được chỉ vị trí nút; nghiên cứu này chưa xác nhận khả năng tự hoàn thành hoặc hiệu quả ngoài sản phẩm thật.” Thiết kế thay thế: tuyển người mới đúng vai trò mục tiêu, dùng kịch bản nhiệm vụ thống nhất với nguyên mẫu đủ chức năng và dữ liệu thử không nhạy cảm; không chỉ nút hay giải thích đường đi trong lượt đo tự lực. Trước phiên, đề xuất chốt thành công là đạt trạng thái lưu kế hoạch đúng, trong một giới hạn thời gian phù hợp tác vụ do nhóm thống nhất; ghi thời gian từ giao nhiệm vụ tới trạng thái đó. Ghi riêng tự hoàn thành, cần gợi ý, bỏ cuộc và lỗi kỹ thuật, không tính lượt cần chỉ dẫn là thành công tự lực. Chỉ hỗ trợ sau khi kết thúc lượt đo tự lực hoặc khi cần bảo vệ người tham gia và ghi lại việc hỗ trợ. Dùng kết quả để sửa khả năng tìm thấy nút và lên kế hoạch kiểm tra lại; nguyên mẫu vẫn chưa xác nhận giữ chân, doanh thu hay tác động trong sản phẩm thật. Cỡ mẫu và tiêu chí đạt phải được thiết kế trước theo câu hỏi và phương pháp nghiên cứu, không bổ sung tùy kết quả.

</details>

## Câu hỏi tự kiểm tra

1. “Giả thuyết sản phẩm bị bác bỏ” khác gì với “không bác bỏ được giả thuyết thống kê chênh lệch bằng 0”?
2. Vì sao tăng mẫu không khắc phục được lỗi chỉ ghi nhận hành vi ở một nhánh?
3. Khi nào tỷ lệ tiếp xúc can thiệp thấp phản ánh giới hạn thật của phương án, thay vì lỗi thử nghiệm?
4. Chỉ số chính vượt ngưỡng nhưng chỉ số bảo vệ vi phạm giới hạn đã chốt thì có đủ cơ sở phát hành rộng không? Vì sao?
5. Khoảng tin cậy 95% có phải xác suất 95% rằng giả thuyết sản phẩm đúng không?
6. Một doanh nghiệp có được dừng ý tưởng khi kết quả chưa phân định không, và phải lưu hồ sơ như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Khác đối tượng và tiêu chí kết luận.** Giả thuyết sản phẩm có thể đòi mức tăng ít nhất +5 điểm phần trăm; dữ liệu hợp lệ với cận trên dưới +5 chống lại tuyên bố đó. Không bác bỏ giả thuyết thống kê chênh lệch bằng 0 chỉ nói chưa có đủ căn cứ theo phép kiểm định để loại giả thuyết ấy, không chứng minh tác động bằng 0 và không tự phân loại mức giá trị sản phẩm.
2. **Vì đó là sai lệch có hệ thống.** Thêm quan sát theo cùng cơ chế mất log vẫn đo không so sánh được, có thể làm khoảng ước lượng hẹp quanh một chênh lệch sai. Cần sửa hoặc khôi phục từ nguồn độc lập đáng tin trước khi suy luận hiệu quả.
3. **Khi can thiệp được đặt và hoạt động đúng như phương án định phát hành.** Việc ít người đi đến điểm vào lúc đó là một phần hiệu quả thực tế của phương án. Nếu cờ tính năng hoặc tải giao diện bị hỏng, trải nghiệm dự định chưa được kiểm tra. Không tự loại người chưa tiếp xúc khỏi phân tích chính để làm đẹp kết quả.
4. **Chưa đủ.** Chỉ số bảo vệ thể hiện giới hạn đánh đổi đã chốt; tăng chỉ số chính không xóa rủi ro về lỗi hoặc chất lượng trải nghiệm. Cần điều tra và xử lý vi phạm, ghi nhận quyết định dừng hoặc hạn chế theo kế hoạch, rồi đánh giá lại trước khi mở rộng.
5. **Không.** Trong cách tiếp cận tần suất, 95% là độ bao phủ dài hạn của quy trình tạo khoảng khi các giả định đúng, không phải xác suất giả thuyết đúng hay xác suất tác động cố định nằm trong khoảng cụ thể đã tính. Khoảng này cũng không tự xử lý sai lệch do sai đối tượng hay hỏng đo lường.
6. **Có, do chi phí cơ hội hoặc giới hạn nguồn lực.** Hồ sơ phải tách trạng thái bằng chứng “chưa phân định” với quyết định quản lý “dừng đầu tư”, nêu lý do và điều kiện xem xét lại. Nếu ghi thành giả thuyết đã sai, đội khác có thể loại nhầm một cơ hội chưa được kiểm tra đủ rõ.

</details>

## Checklist nghiệm thu

- [ ] Giả thuyết ghi đủ đối tượng, hoàn cảnh, can thiệp, hành vi kết quả và cửa sổ quan sát.
- [ ] Ngưỡng giá trị được chốt trước; phân biệt rõ điểm phần trăm với thay đổi tương đối.
- [ ] Phép kiểm tra quan sát đúng tuyên bố cần kiểm chứng, không lấy ý định thay hành vi hoặc lượt bấm thay giá trị dài hạn.
- [ ] Đã lưu bằng chứng xác minh phân nhóm, tiêu chí tuyển và triển khai ở cả đối chứng lẫn can thiệp; ghi rõ phạm vi còn giới hạn.
- [ ] Đơn vị phân tích phù hợp đơn vị phân nhóm; tử số, mẫu số, chống trùng và cửa sổ đủ quan sát có định nghĩa kiểm tra được.
- [ ] Có kết quả kiểm tra thiếu dữ liệu, đối soát ghi nhận và độ trễ; mọi nguồn khôi phục hoặc quy tắc loại trừ đều có căn cứ, không chọn theo hướng kết quả.
- [ ] Báo cáo có ước lượng, khoảng bất định, phương pháp và so sánh với ngưỡng; không kết luận chỉ bằng p-value hoặc số đã làm tròn.
- [ ] Đã tách phân tích chính với phân tích khám phá; lưu lịch sử lần thử và xử lý việc xem nhiều chỉ số hoặc phân khúc theo kế hoạch.
- [ ] Có kết quả chỉ số bảo vệ theo cửa sổ đã chốt; nêu rõ cách xử lý nếu vượt giới hạn hoặc thiếu dữ liệu bảo vệ.
- [ ] Biên bản tách chất lượng bằng chứng, nhãn kết luận và quyết định đầu tư; ghi ngoại lệ, giới hạn suy rộng, người phụ trách và điều kiện xem xét lại.

## Kết luận

Muốn bác bỏ một giả thuyết sản phẩm, trước hết phải có một giả thuyết đủ cụ thể và một phép kiểm tra đủ phù hợp. Sau đó mới xem bằng chứng có loại trừ được mức giá trị mà nhóm cần hay không.

Giữ riêng ba điều trong mọi cuộc thảo luận: **chất lượng bằng chứng, kết luận về giả thuyết và quyết định đầu tư**. Một thử nghiệm yếu không cứu được ý tưởng; một kết quả chưa rõ không chứng minh ý tưởng sai; một kết quả âm đáng tin có thể là lý do tốt nhất để chuyển nguồn lực sang cơ hội có giá trị hơn.

## Tài liệu tham khảo

1. [American Statistical Association: Statement on Statistical Significance and P-Values](https://www.amstat.org/asa/files/pdfs/p-valuestatement.pdf). Tra sáu nguyên tắc về p-value, ý nghĩa thống kê, kích thước tác động và yêu cầu không quyết định chỉ bằng một ngưỡng thống kê.
2. [NIST/SEMATECH e-Handbook: What are confidence intervals?](https://www.itl.nist.gov/div898/handbook/prc/section1/prc14.htm). Tra ý nghĩa mức tin cậy, độ bao phủ dài hạn và khác biệt giữa khoảng một phía với hai phía; đây là nền để đọc độ bất định thay vì chỉ nhìn ước lượng điểm.
3. [Microsoft Research: Data Quality, Fundamental Building Blocks for Trustworthy A/B Testing Analysis](https://www.microsoft.com/en-us/research/articles/data-quality-fundamental-building-blocks-for-trustworthy-a-b-testing-analysis/). Tra các kiểm tra mất dữ liệu, trùng lặp, độ trễ, thông tin phân nhóm và đơn vị ngẫu nhiên hóa để đánh giá khả năng tin cậy của kết quả thử nghiệm.
