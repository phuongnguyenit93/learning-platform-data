# Thiết kế growth loop và phân biệt với funnel tuyến tính

> **Trọng tâm bài học:** Thiết kế growth loop bằng cách chỉ ra đầu ra có giá trị của một lượt được tái sử dụng thành đầu vào đủ điều kiện cho lượt kế tiếp như thế nào. **Nguyên tắc cốt lõi:** Dùng funnel để chẩn đoán từng bước, nhưng chỉ đánh giá cải tiến khi đã đo đầu ra toàn vòng, độ trễ và chất lượng, thay vì coi nhiều lời mời hay đăng ký là tăng trưởng bền vững.

## Mục tiêu học tập

Trong quản lý sản phẩm, tăng trưởng bền vững bắt đầu từ việc người dùng nhận được giá trị và có lý do quay lại. Một chiến dịch có thể đưa nhiều người vào sản phẩm, nhưng không tự tạo ra cơ chế để kết quả của hôm nay trở thành đầu vào cho ngày mai.

Sau bài này, bạn có thể:

- Phân biệt funnel chuyển đổi với growth loop bằng quan hệ giữa đầu ra và đầu vào.
- Vẽ một vòng tăng trưởng gắn với vấn đề người dùng và giá trị cốt lõi của sản phẩm.
- Chọn đơn vị phân tích, sự kiện kích hoạt, hệ số vòng lặp và độ trễ phù hợp.
- Tìm mắt xích giới hạn tăng trưởng và thiết kế thử nghiệm có thể kiểm chứng.
- Phát hiện và giải thích các vòng tăng trưởng thiếu thực chất, gây phiền hoặc làm giảm chất lượng người dùng.

Các sản phẩm, tình huống và số liệu trong bài đều là ví dụ giả định để học phương pháp, không phải benchmark của thị trường.

## 1. Hai cách nhìn cùng một hệ thống tăng trưởng

### 1.1. Funnel giúp thấy người dùng đi qua từng bước

Funnel là mô hình mô tả một tập đối tượng đi qua các trạng thái theo thứ tự, thường từ tiếp cận đến một kết quả mong muốn:

```text
Nhìn thấy lời giới thiệu
        ↓
Mở trang sản phẩm
        ↓
Đăng ký
        ↓
Hoàn thành hành động tạo giá trị đầu tiên
        ↓
Trở thành người dùng trả phí
```

Với một nhóm đối tượng được xác định nhất quán, funnel cho biết có bao nhiêu người đến mỗi bước và rời đi ở đâu. Ví dụ, nhiều người đăng ký nhưng ít người tạo được dự án đầu tiên có thể gợi ý vấn đề ở giai đoạn kích hoạt. Cần nghiên cứu thêm để biết đó là khó sử dụng, sai kỳ vọng hay nhu cầu chưa đủ mạnh.

Funnel tuyến tính kết thúc ở đầu ra đã chọn. Nó chưa nói đầu ra đó có tạo ra người dùng mới, nội dung mới hay nguồn lực để khởi động một lượt tăng trưởng tiếp theo hay không. Một funnel có chuyển đổi tốt vẫn có thể phụ thuộc hoàn toàn vào nguồn đầu vào mua từ bên ngoài.

### 1.2. Growth loop làm rõ cơ chế tái tạo đầu vào

Growth loop là mô hình trong đó một phần đầu ra của chuỗi hoạt động quay lại tạo ra đầu vào cho lượt hoạt động tiếp theo. Điều quan trọng là cơ chế nhân quả nối hai lượt, không phải hình mũi tên được vẽ thành vòng tròn.

Một cấu trúc khái quát; cạnh quay lại đầu thể hiện hành vi cần được kiểm chứng:

```mermaid
flowchart TD
    A["Người dùng đủ điều kiện bắt đầu"] --> B["Thực hiện hành động vì nhu cầu thật"]
    B --> C["Nhận giá trị và tạo đầu ra tái sử dụng được"]
    C --> D["Đầu ra đến đúng đối tượng tiếp theo"]
    D --> E["Đối tượng mới trải nghiệm giá trị"]
    E --> F["Có nhu cầu và khả năng tạo lượt tiếp theo"]
    F -->|Đủ điều kiện mới| A
    D --> G["Không phù hợp hoặc không đạt giá trị"]
    G --> H["Điều tra rơi rụng bằng funnel và phản hồi"]
```

Ví dụ với ứng dụng phối hợp công việc CộngViệc:

1. Một người đã dùng CộngViệc để làm rõ việc cần làm trong dự án.
2. Người đó chia sẻ một công việc cho đồng nghiệp có liên quan.
3. Đồng nghiệp mở được ngữ cảnh và hoàn thành một phần công việc.
4. Hai bên thấy việc phối hợp rõ ràng hơn. Người được mời đã trải nghiệm giá trị thật.
5. Khi có một nhu cầu phối hợp khác, một phần người mới này tiếp tục chia sẻ công việc cho người chưa dùng sản phẩm.

Đầu ra có thể trở thành đầu vào mới là **người cộng tác đã trải nghiệm giá trị và có khả năng tiếp tục phối hợp**, không chỉ là số lời mời gửi đi. Nếu người nhận chỉ đăng ký để xem một thông báo rồi bỏ sản phẩm, mắt xích khép vòng chưa được chứng minh.

### 1.3. Ba câu hỏi để kiểm tra một loop

- **Đầu ra là gì?** Người dùng đã kích hoạt, nội dung có ích, nguồn cung, tiền đóng góp hay một tài sản khác?
- **Đầu ra tạo đầu vào mới bằng cách nào?** Ai nhìn thấy nó, vì sao họ hành động và sản phẩm đưa họ đến giá trị ra sao?
- **Điều gì lặp lại được?** Đối tượng mới có đủ nhu cầu, quyền truy cập và động lực để thực hiện hành động tạo đầu ra tương tự không?

Nếu không trả lời được câu thứ hai, bạn mới có một chuỗi chuyển đổi. Nếu câu thứ ba chỉ đúng với người dùng đầu tiên, vòng lặp có thể phụ thuộc vào một nhóm đặc biệt và khó mở rộng.

## 2. Funnel và loop bổ sung cho nhau

| Góc nhìn | Funnel tuyến tính | Growth loop |
|---|---|---|
| Câu hỏi chính | Bao nhiêu đối tượng đi từ bước này sang bước kia? | Đầu ra của một lượt tạo đầu vào cho lượt sau ra sao? |
| Đơn vị thường gặp | Người dùng, tài khoản, phiên truy cập hoặc cơ hội bán hàng trong một cohort | Người dùng, nội dung, nguồn cung, tiền hoặc tài sản được tái tạo qua các lượt |
| Điểm mạnh | Chẩn đoán rơi rụng ở các bước chuyển đổi | Làm rõ cơ chế tích lũy và phụ thuộc giữa các lượt tăng trưởng |
| Điều dễ bỏ sót | Chất lượng nguồn vào và khả năng tái tạo sau chuyển đổi | Chi tiết rơi rụng bên trong từng mắt xích và giới hạn của thị trường |
| Rủi ro khi dùng đơn độc | Tối ưu chuyển đổi nhưng vẫn phải mua toàn bộ đầu vào | Vẽ vòng hấp dẫn nhưng thiếu số đo và quan hệ nhân quả |

Trong ví dụ CộngViệc, mắt xích “người được mời trở thành người dùng có giá trị” chứa một funnel nhỏ:

```text
Nhận lời mời hợp lệ → Mở lời mời → Tham gia → Phối hợp thành công
```

Nhóm sản phẩm dùng loop để hiểu vì sao cần cải thiện mắt xích này, rồi dùng funnel để tìm bước đang gây thất thoát. Sau đó họ quay lại đo toàn vòng để kiểm tra cải thiện cục bộ có tạo thêm người dùng chất lượng hay không.

Một funnel có thể được phân tích theo nhiều cohort và nhiều nguồn vào. Một mô hình loop cũng có thể có nhiều nhánh, độ trễ và điểm rò rỉ. “Tuyến tính” và “vòng lặp” là hai cách biểu diễn để phục vụ câu hỏi phân tích, không phải hai loại sản phẩm loại trừ lẫn nhau.

## 3. Những cơ chế vòng lặp thường dùng

### 3.1. Vòng chia sẻ hoặc giới thiệu

```text
Người dùng nhận giá trị
→ Có lý do giới thiệu/chia sẻ
→ Người phù hợp nhận và trải nghiệm sản phẩm
→ Một phần trở thành người dùng có thể giới thiệu tiếp
```

Động lực có thể là giúp bạn bè, cùng hoàn thành một việc hoặc nhận một lợi ích giới thiệu minh bạch. Phần thưởng không phải điều kiện bắt buộc. Nếu có thưởng, cần kiểm tra người được giới thiệu có tiếp tục dùng sau khi hết thưởng hay không và chi phí có vượt giá trị tạo ra không.

Số lời mời là hoạt động đầu vào của một mắt xích, không phải kết quả tăng trưởng cuối cùng. Lời mời tới người không phù hợp có thể tăng khiếu nại và làm giảm niềm tin của cả người gửi lẫn người nhận.

### 3.2. Vòng nội dung và khả năng khám phá

```text
Người dùng tạo nội dung hữu ích
→ Nội dung được tìm thấy qua chia sẻ, tìm kiếm hoặc khám phá trong sản phẩm
→ Người mới giải quyết được nhu cầu nhờ nội dung
→ Một phần người mới trở thành người đóng góp nội dung hữu ích
```

Cần có mắt xích phân phối. Một triệu trang không ai tìm thấy không tự tạo thành vòng tăng trưởng. Cũng cần có cơ chế bảo đảm chất lượng, quyền xuất bản và khả năng kiểm duyệt. Tối đa số bài đăng có thể làm giảm tỷ lệ nội dung hữu ích, khiến toàn vòng yếu đi.

Nếu người đọc mới không tạo nội dung, mô hình vẫn có thể có nhánh doanh thu hoặc nhánh đóng góp khác. Phải vẽ rõ nhánh đó thay vì mặc định mọi người đọc đều chuyển thành tác giả.

### 3.3. Vòng cộng tác và mở rộng trong tổ chức

```text
Một nhóm giải quyết được công việc
→ Kết quả cần người khác cùng xem hoặc tham gia
→ Đồng nghiệp trải nghiệm giá trị trong công việc thật
→ Nhiều nhóm có nhu cầu triển khai sản phẩm
→ Có thêm công việc và cơ hội cộng tác
```

Ở sản phẩm doanh nghiệp, tăng số thành viên trong một tổ chức, tăng số nhóm và có thêm tổ chức khách hàng là ba kết quả khác nhau. Đừng gọi tất cả là “khách hàng mới”. Rào cản về quyền truy cập, bảo mật, quản trị và phê duyệt mua hàng có thể làm vòng lặp kéo dài dù trải nghiệm của cá nhân rất tốt.

### 3.4. Vòng tái đầu tư có trả phí

```text
Khách hàng tạo doanh thu và phần đóng góp thực
→ Có ngân sách tái đầu tư thu hút khách hàng
→ Có thêm khách hàng phù hợp
→ Có thêm phần đóng góp để tái đầu tư
```

Đây là cơ chế kinh tế có điều kiện, không phải tăng trưởng miễn phí. Đầu vào để tái đầu tư phải tính trên phần tiền thực sự khả dụng sau các chi phí cần thiết, không lấy toàn bộ doanh thu làm ngân sách. Cần xét thời gian thu tiền, chi phí phục vụ, hoàn tiền, hiệu quả kênh và khả năng chi trả trong lúc chờ hoàn vốn.

### 3.5. Vòng giá trị giúp giữ chân

```text
Người dùng sử dụng sản phẩm
→ Tích lũy kết quả hoặc ngữ cảnh hữu ích
→ Lần dùng sau giải quyết công việc tốt hơn
→ Người dùng có lý do quay lại
→ Có thêm kết quả hoặc ngữ cảnh hữu ích
```

Ví dụ, nhật ký học tập giúp người dùng biết mình cần ôn gì ở lần sau. Vòng giữ chân tăng giá trị của nền người dùng hiện có, nhưng không tự động tạo người dùng mới. Muốn giải thích tăng trưởng người dùng, phải chỉ ra nó nối với vòng thu hút nào hoặc làm giảm mất người dùng ra sao.

Tương tự, “càng nhiều dữ liệu, mô hình càng tốt” chỉ là giả thuyết. Dữ liệu có thể nhiễu, thiếu đại diện hoặc không cải thiện quyết định. Chỉ nên đưa một vòng học từ dữ liệu vào mô hình khi có đường nối rõ từ dữ liệu đến chất lượng sản phẩm, từ chất lượng đến hành vi và từ hành vi đến dữ liệu mới, trong phạm vi quyền riêng tư được phép.

## 4. Phân biệt loop, hiệu ứng mạng và việc quay lại

Ba khái niệm này có thể liên quan nhưng không đồng nhất:

- **Growth loop:** đầu ra tái tạo đầu vào qua một cơ chế cụ thể.
- **Hiệu ứng mạng:** giá trị người dùng nhận được tăng nhờ có thêm những người tham gia phù hợp hoặc nhờ tương tác giữa các bên. Thêm người không liên quan không bảo đảm giá trị tăng.
- **Giữ chân:** người dùng tiếp tục nhận giá trị và sử dụng sản phẩm theo nhịp phù hợp với nhu cầu.

Một chương trình giới thiệu có thể mang thêm khách hàng cho công cụ cá nhân mà không làm công cụ đó hữu ích hơn cho người cũ. Nó có loop thu hút nhưng chưa chứng minh hiệu ứng mạng. Một hệ thống cộng tác có thể có hiệu ứng mạng trong từng nhóm nhưng không lan sang nhóm mới. Một thông báo nhắc quay lại có thể tăng số phiên mở ứng dụng nhưng chưa tạo thêm giá trị hay khép một vòng tăng trưởng.

Khi đánh giá, hãy gọi đúng cơ chế đang được kiểm chứng thay vì gắn mọi tăng trưởng hữu cơ với hiệu ứng mạng.

## 5. Thiết kế một growth loop từ vấn đề người dùng

### Bước 1: Chốt nhu cầu và sự kiện tạo giá trị

Bắt đầu bằng một phân khúc cụ thể. Với CộngViệc, có thể chọn nhóm dự án nhỏ đang thất lạc quyết định trong nhiều đoạn chat. Giá trị mong muốn là biết rõ ai làm gì và nhận được phản hồi đúng ngữ cảnh.

Một sự kiện kích hoạt phù hợp hơn “đã đăng ký” có thể là:

> Trong bảy ngày từ khi tham gia, người dùng đóng góp vào một công việc được chia sẻ và nhận được phản hồi hoặc xác nhận từ một thành viên khác.

Đây là định nghĩa vận hành để đo, vẫn cần kiểm chứng xem nó có liên hệ với giá trị lâu dài hay không. Không chọn một hành động chỉ vì dễ ghi log.

### Bước 2: Chọn đầu ra có thể tái tạo

Tự hỏi việc giải quyết nhu cầu trên có tạo ra thứ gì người khác cần không. Trong trường hợp này, đó là một công việc có ngữ cảnh mà một đồng nghiệp thực sự cần tham gia, cùng một người mới đã học được cách phối hợp bằng sản phẩm.

Một nút “mời bạn bè” không gắn với công việc không đủ để hình thành cơ chế. Tính năng là phương tiện, còn loop phải giải thích hành vi và động lực của người tham gia.

### Bước 3: Vẽ đường khép vòng và nêu giả định ở mỗi cạnh

| Cạnh trong vòng | Giả định cần đúng | Bằng chứng có thể thu thập |
|---|---|---|
| Nhận giá trị → chia sẻ công việc | Người dùng có nhu cầu phối hợp thật | Phỏng vấn theo công việc gần nhất; quan sát hành vi chia sẻ đúng ngữ cảnh |
| Chia sẻ → người nhận mở | Người nhận nhận ra người gửi và hiểu lý do tham gia | Tỷ lệ mở theo ngữ cảnh; phản hồi về độ rõ ràng; tỷ lệ báo phiền |
| Mở → phối hợp thành công | Người nhận có quyền truy cập và ít ma sát đủ để làm việc | Funnel tham gia; lỗi quyền truy cập; thời gian đến đóng góp đầu tiên |
| Phối hợp → trở thành người tạo chia sẻ tiếp | Người mới có nhu cầu tương tự và biết cách bắt đầu | Cohort người được mời tạo công việc mới; phỏng vấn người không tiếp tục |

Mỗi cạnh nên có một lời giải thích có thể sai. “Người dùng thích sản phẩm nên sẽ chia sẻ” quá chung để thử nghiệm.

### Bước 4: Xác định ranh giới đo

Ghi rõ trước khi phân tích:

- Đơn vị là người, nhóm, tổ chức hay nội dung.
- Ai đủ điều kiện bắt đầu vòng lặp.
- Thế nào là người mới; người đã tồn tại trong hệ thống không được tính thành người mới chỉ vì vào thêm dự án.
- Khoảng thời gian quan sát hành động và thời hạn chờ kết quả.
- Cách xử lý một người nhận nhiều lời mời hoặc đến từ nhiều kênh.
- Hành vi nào được xem là kích hoạt và hành vi nào được xem là giữ chân.

Nếu đo theo người, cần có cách nối danh tính giữa lần mở lời mời và tài khoản sau đăng ký theo quyền truy cập dữ liệu được phép. Nếu chỉ đo được số lượt nhấp ẩn danh, hãy giữ nhãn “lượt nhấp”, không gọi đó là số người duy nhất.

### Bước 5: Tìm chỗ rò rỉ và giới hạn

Một loop có thể bị giới hạn bởi nhu cầu chia sẻ, chất lượng đầu ra, khả năng phân phối, ma sát tham gia hoặc khả năng người mới tạo lượt tiếp theo. Còn có giới hạn ngoài sản phẩm: quy mô thị trường, độ trùng lặp giữa mạng quan hệ, chu kỳ mua và nguồn lực phục vụ.

Đừng chỉ chọn tỷ lệ thấp nhất để sửa. Một bước có tỷ lệ thấp có thể là bộ lọc cần thiết để bảo vệ chất lượng. Cần so sánh tác động dự kiến trên toàn vòng, độ tin cậy của bằng chứng, chi phí, thời gian triển khai và rủi ro.

### Bước 6: Đưa giả thuyết vào lộ trình và ra mắt có kiểm soát

Một hạng mục lộ trình nên mô tả kết quả cần học, không chỉ tính năng:

> Làm rõ công việc và người gửi trên trang nhận lời mời để tăng số người được mời phối hợp thành công, trong khi không tăng phản hồi về truy cập sai quyền hoặc lời mời gây phiền.

Ra mắt cho một phạm vi nhỏ đủ quan sát, kiểm tra đo lường và các chỉ số bảo vệ, rồi mới mở rộng. Dữ liệu sau ra mắt có thể dẫn đến cải thiện, giữ nguyên, đổi thiết kế hoặc dừng vòng thử nghiệm.

## 6. Định lượng một vòng giới thiệu

### 6.1. Hệ số tạo người dùng đã kích hoạt

Xét 1.000 người dùng mới của CộngViệc đã kích hoạt. Mỗi người chỉ được đưa vào nhóm bắt đầu một lần. Trong cửa sổ 14 ngày đầu từ lúc kích hoạt, có các số liệu giả định:

| Đại lượng | Giá trị | Định nghĩa |
|---|---:|---|
| Số người bắt đầu, N₀ | 1.000 | Người dùng đã kích hoạt, đủ điều kiện chia sẻ |
| i | 2 | Số người nhận mới hợp lệ trung bình trên mỗi người bắt đầu, tính cả người không mời ai |
| pₒ | 50% | Tỷ lệ người nhận hợp lệ mở lời mời |
| pⱼ | 40% | Tỷ lệ người đã mở trở thành thành viên |
| pₐ | 50% | Tỷ lệ thành viên mới đạt sự kiện kích hoạt trong bảy ngày sau tham gia |

Trong bảng, người nhận mới đã được loại trùng và quy thuộc nhất quán cho một người giới thiệu. Các tỷ lệ là xác suất có điều kiện theo đúng thứ tự; không dùng các tỷ lệ có mẫu số khác rồi nhân tùy ý. Để có kết quả đầy đủ, phải chờ cả thời hạn theo dõi kích hoạt của những người tham gia cuối cửa sổ.

Với các định nghĩa trên:

```text
K_A = i × pₒ × pⱼ × pₐ
    = 2 × 0,50 × 0,40 × 0,50
    = 0,20

Số người mới đã kích hoạt được quy thuộc cho lượt đầu
    = 1.000 × 0,20
    = 200 người
```

K_A là số người mới đã kích hoạt được ghi nhận trung bình trên mỗi người bắt đầu trong cửa sổ đã định nghĩa. Nó không phải tỷ lệ tăng trưởng tổng sản phẩm, không phải tỷ lệ giữ chân và không tự chứng minh 200 người đều tăng thêm nhờ tính năng. Một số người có thể đã tham gia theo cách khác; thử nghiệm có đối chứng giúp ước lượng phần tăng thêm đó.

### 6.2. Đọc hệ số mà không cường điệu

Trong mô hình nhánh đơn giản, giả sử mỗi người mới đều có cùng K_A, mỗi người chỉ bắt đầu một lượt, không có trùng lặp và không thêm đầu vào bên ngoài:

```text
Lượt 0: 1.000 người bắt đầu
Lượt 1:   200 người mới đã kích hoạt
Lượt 2:    40 người mới đã kích hoạt
Lượt 3:     8 người mới đã kích hoạt
```

Với K_A = 0,20 < 1, nhánh tăng trưởng này nhỏ dần qua từng lượt. Tổng lý thuyết của cả chuỗi là:

```text
N_tổng = N₀ / (1 − K_A)
       = 1.000 / 0,80
       = 1.250 người
```

1.250 là tổng người từng được tạo ra trong mô hình lý tưởng hóa, gồm 1.000 người đầu và 250 người mới ở mọi lượt sau. Nó không phải số người đang hoạt động cùng một thời điểm. Mô hình cũng chưa tính những lần mời lặp lại ngoài cửa sổ đã chọn, mất người dùng hay giới hạn thị trường.

K_A < 1 vẫn có thể là một cơ chế hữu ích nếu làm tăng hiệu quả của những nguồn thu hút khác với chất lượng tốt. K_A > 1 trong một cohort nhỏ cũng không bảo đảm tăng trưởng vô hạn: nhóm dễ chuyển đổi có thể hết, mạng quan hệ chồng lấn và chi phí phục vụ có thể tăng.

### 6.3. Thời gian đi hết một vòng

Hai loop có cùng hệ số có thể cho tốc độ tích lũy rất khác nếu thời gian tạo ra lượt tiếp theo khác nhau. Với ví dụ trên, có thể đo thời gian từ lúc người giới thiệu kích hoạt đến lúc người được mời kích hoạt.

Không chỉ xem trung vị của các lượt thành công. Cần xem thêm phân bố thời gian, tỷ lệ chưa hoàn tất sau một mốc cố định và các cohort đã đủ thời gian theo dõi. Chỉ lấy người hoàn tất sớm sẽ làm vòng trông nhanh hơn thực tế.

Rút ngắn thời gian phải giữ được chất lượng. Cho người nhận vào dự án nhanh hơn nhưng bỏ qua quyền truy cập là cải thiện giả; gửi dồn thông báo có thể tăng tốc lượt đầu nhưng làm người dùng rời bỏ sau đó.

### 6.4. Tách thu hút, giữ chân và nền người dùng hoạt động

Một phương trình kế toán theo kỳ giúp tránh nhầm lẫn:

```text
Người hoạt động kỳ sau
= Người hiện tại còn hoạt động
+ Người mới hoạt động nhờ loop
+ Người mới hoạt động từ nguồn khác
+ Người cũ quay lại sau thời gian ngừng dùng
```

Các nhóm phải không chồng lấn và dùng chung định nghĩa “hoạt động”. Người cũ quay lại không phải người mới. Người gia nhập nhưng chưa đạt giá trị không tự động được tính vào nhóm hoạt động có ý nghĩa.

Không cộng trực tiếp K_A ở ví dụ vào một tỷ lệ giữ chân tháng rồi gọi kết quả là tăng trưởng. Hai số đó có cửa sổ, cohort và điều kiện khác nhau. Muốn dự báo nền người dùng, cần căn thời gian phát sinh đầu ra, khả năng duy trì của người mới và nguồn vào ngoài loop.

## 7. Chọn điểm can thiệp bằng tác động toàn vòng

Với số liệu ban đầu, nhóm có hai ý tưởng:

| Phương án | i | pₒ | pⱼ | pₐ | K_A dự kiến |
|---|---:|---:|---:|---:|---:|
| Hiện tại | 2 | 50% | 40% | 50% | 0,20 |
| A: làm rõ ngữ cảnh và đơn giản hóa tham gia | 2 | 50% | 50% | 60% | 0,30 |
| B: thúc người dùng gửi gấp đôi lời mời, nhưng người nhận kém phù hợp hơn | 4 | 25% | 40% | 50% | 0,20 |

Các giá trị của A và B là giả định cần thử, không phải kết quả đã đạt. Theo mô hình, A tạo 300 người mới đã kích hoạt trên 1.000 người bắt đầu, nhiều hơn 100 người so với hiện tại. B tăng số lời mời nhưng không tăng đầu ra có giá trị, chưa kể có thể tăng phiền nhiễu.

Nếu chỉ tăng pⱼ từ 40% lên 50% và giữ các yếu tố khác nguyên, hệ số tăng 25% tương đối, từ 0,20 lên 0,25. Nếu chỉ tăng pₐ từ 50% lên 60%, hệ số tăng 20% tương đối, lên 0,24. Khi cả hai thay đổi như A, hệ số tăng 50% tương đối, lên 0,30. Đây là tăng tương đối; thay đổi pⱼ từ 40% lên 50% là tăng **10 điểm phần trăm**, không phải 10% tương đối.

Các tỷ lệ thực tế thường phụ thuộc nhau. Mở rộng tệp người nhận có thể làm giảm mức phù hợp; giảm bước đăng ký có thể thay đổi thành phần người tham gia. Vì vậy, phép tính dùng để ưu tiên giả thuyết chứ không thay thế kiểm chứng.

Khi xếp ưu tiên, hỏi thêm:

- Sự thay đổi có giải quyết điểm đau đã quan sát hay chỉ làm số đo đẹp hơn?
- Có thể kiểm chứng với phạm vi, dữ liệu và thời gian hiện có không?
- Phần tăng thêm có còn chất lượng sau giai đoạn kích hoạt không?
- Chi phí hỗ trợ, kiểm duyệt hoặc khuyến khích có làm mất lợi ích không?
- Phương án có xâm phạm quyền riêng tư hoặc làm sai kỳ vọng của người dùng không?

## 8. Đo lường để biết vòng có thực sự hoạt động

### 8.1. Ghi sự kiện theo cơ chế, không chỉ theo màn hình

Một bộ sự kiện khái niệm cho CộngViệc có thể gồm:

| Sự kiện | Điều cần phân biệt |
|---|---|
| `user_activated` | Người dùng đạt giá trị theo định nghĩa đã thống nhất, không chỉ hoàn tất hồ sơ |
| `collaboration_invite_created` | Lời mời được tạo chủ động cho một công việc có ngữ cảnh |
| `collaboration_invite_delivered` | Lời mời đến được kênh nhận, khác với mới gửi yêu cầu |
| `collaboration_invite_opened` | Lượt mở có thể nối với lời mời; không mặc định một lượt là một người mới |
| `workspace_joined` | Người tham gia là tài khoản mới hay tài khoản đã tồn tại |
| `collaboration_value_reached` | Có đóng góp và tương tác tạo giá trị, không chỉ vào xem |
| `qualified_invite_created_by_invitee` | Người được mời tiếp tục tạo lượt mới trong điều kiện đã chọn |

Chỉ thu thập các trường cần thiết để liên kết và phân tích, chẳng hạn mã lời mời, mã người dùng nội bộ, mã không gian làm việc, thời điểm, nguồn và biến thể thử nghiệm. Không cần đưa nội dung riêng tư của công việc hay địa chỉ liên hệ dạng thô vào log phân tích để đếm một loop.

Thực hiện kiểm tra gửi trùng sự kiện, sự kiện đến trễ, lời mời hết hạn, tài khoản đã tồn tại và trường hợp cùng một người được nhiều người mời. Thống nhất quy tắc trước khi đọc kết quả để tránh thay định nghĩa theo phương án có lợi.

### 8.2. Ghép chỉ số vòng lặp với chỉ số chất lượng

Một bảng theo dõi hữu ích có thể gồm:

- **Quy mô đầu vào:** số người đủ điều kiện bắt đầu, không chỉ tổng tài khoản.
- **Đầu ra toàn vòng:** người mới đã kích hoạt trên mỗi người đủ điều kiện; số tuyệt đối đi kèm tỷ lệ.
- **Chất lượng:** tỷ lệ người được mời còn tạo giá trị sau 30 ngày, so với các cohort phù hợp.
- **Tốc độ:** thời gian đến kích hoạt của người được mời và tỷ lệ hoàn tất trong thời hạn.
- **Sức khỏe:** khiếu nại lời mời, hủy nhận, lỗi quyền truy cập, tài khoản gian lận, chi phí phục vụ.
- **Độ khép vòng:** tỷ lệ và số lượng người được mời tạo ra lượt tiếp theo có chất lượng.

Định nghĩa “giữ chân 30 ngày” phải phù hợp nhịp dùng sản phẩm, ví dụ có một hành động tạo giá trị trong một khoảng quan sát quanh mốc đó. Không trộn định nghĩa dùng đúng ngày thứ 30 với định nghĩa quay lại bất kỳ lúc nào trong 30 ngày.

Một dashboard có tổng lời mời tăng nhưng người mới đạt giá trị không đổi là tín hiệu cần điều tra, không phải kết luận thành công.

## 9. Thử nghiệm giả thuyết loop

### 9.1. Viết giả thuyết có thể bị bác bỏ

Ví dụ:

> Với người nhận lời mời chưa có tài khoản, hiển thị rõ người gửi và công việc cần phối hợp trước bước tham gia sẽ tăng số người đạt giá trị trong bảy ngày trên mỗi người bắt đầu vòng. Thay đổi không được làm tăng truy cập trái phép hoặc phản hồi lời mời gây phiền.

Bản thử nghiệm cần chốt:

1. Phân khúc và đơn vị được đưa vào thử nghiệm.
2. Trải nghiệm thay đổi, nhóm đối chứng và lý do dự kiến có tác động.
3. Chỉ số quyết định toàn vòng, các chỉ số giải thích từng bước và chỉ số bảo vệ.
4. Cửa sổ hành động, thời gian chờ đủ kết quả và tiêu chí đọc dữ liệu.
5. Quy tắc triển khai tiếp, sửa hoặc dừng.

Nếu mẫu nhỏ, có thể thử nguyên mẫu và phỏng vấn để xác nhận người nhận hiểu đúng ngữ cảnh trước. Bằng chứng định tính giúp tìm cơ chế nhưng chưa cho biết độ lớn tác động tăng trưởng.

### 9.2. Cẩn thận với tương tác giữa các nhóm

Loop cộng tác dễ có ảnh hưởng chéo: người trong nhóm thử nghiệm gửi lời mời cho người trong nhóm đối chứng, hoặc cùng một tổ chức nhận hai trải nghiệm khác nhau. Ngẫu nhiên theo cá nhân có thể không giữ được hai nhóm độc lập.

Tùy cơ chế, có thể cần phân nhóm theo không gian làm việc, tổ chức hoặc một cụm tương tác phù hợp. Đổi đơn vị phân nhóm ảnh hưởng đến lượng dữ liệu cần có và cách phân tích, nên thống nhất với người phụ trách dữ liệu trước khi chạy. Nếu không kiểm soát được ảnh hưởng chéo, phải ghi giới hạn khi diễn giải kết quả.

### 9.3. Đừng kết luận quá sớm

- Chờ cohort đủ thời gian tham gia, kích hoạt và có dữ liệu chất lượng cần thiết.
- So sánh theo nguồn, phân khúc và quy mô nhóm để tránh một biến động cơ cấu che mất vấn đề.
- Báo mức độ bất định của ước lượng, không chỉ một phần trăm tăng đẹp.
- Không dừng ngay khi một lần xem dữ liệu cho kết quả thuận lợi nếu thiết kế không cho phép đọc liên tục theo cách đó.
- Kiểm tra phần tăng thêm thay vì chỉ quy thuộc toàn bộ người được mời cho tính năng.

Thành công ở một mắt xích nhưng thất bại ở giữ chân có thể là bằng chứng rằng sản phẩm thu hút sai người, định nghĩa kích hoạt yếu hoặc nhu cầu chưa đủ mạnh. Cách xử lý có thể là sửa định vị và giá trị cốt lõi, thay vì thúc thêm lời mời.

## 10. Sản phẩm mẫu: bản thiết kế loop cộng tác CộngViệc

### 10.1. Bối cảnh và đầu vào

Nhóm dự án nhỏ cần chốt trách nhiệm và phản hồi ngay trên công việc, thay vì tìm lại nhiều đoạn chat. PM chọn vòng cộng tác ở mục 1.2, dùng cohort giả định 1.000 người đã kích hoạt tại ngày D0 của mục 6. Dữ liệu nền đã đủ thời gian theo dõi: 2.000 người nhận mới hợp lệ, 1.000 người mở, 400 người tham gia và 200 người được kích hoạt. Không có dữ liệu thực tế nào của khách hàng trong ví dụ này.

Nhiệm vụ sản phẩm là làm rõ ngữ cảnh lời mời mà không mở rộng quyền xem ngoài ý muốn. Đầu ra dưới đây là **bản đặc tả quyết định và đo lường** có thể giao cho thiết kế, kỹ thuật và dữ liệu cùng nghiệm thu, không chỉ là một ý tưởng “thêm nút chia sẻ”.

### 10.2. Bản đặc tả đầu-cuối

| Thành phần | Quy tắc đã chốt cho ví dụ |
|---|---|
| Đối tượng bắt đầu | Người dùng mới đã kích hoạt, có ít nhất một công việc được phép chia sẻ; mỗi người vào mẫu số N₀ một lần, kể cả không mời ai |
| Nhu cầu khởi phát | Người gửi cần một đồng nghiệp đóng góp vào công việc cụ thể; hệ thống không tự nhập danh bạ hay tự gửi lời mời |
| Tài sản đầu ra | Lời mời gắn với một công việc và quyền được người gửi cấp, cùng ngữ cảnh tối thiểu được phép hiển thị |
| Trải nghiệm người nhận | Xác minh lời mời còn hiệu lực và đúng người nhận trước khi hiện ngữ cảnh; đăng nhập hoặc tạo tài khoản rồi tham gia theo đúng quyền |
| Cửa sổ hành động | Tạo lời mời, mở và tham gia trong khoảng từ lúc người giới thiệu kích hoạt đến trước thời điểm đủ 14 ngày; không đưa hành động ngoài cửa sổ vào chuỗi này |
| Kích hoạt người mới | Trong bảy ngày sau tham gia, có đóng góp vào công việc và nhận phản hồi hoặc xác nhận từ thành viên khác; mỗi người mới chỉ vào tử số một lần |
| Quy thuộc | Trong các lời mời hợp lệ đã mở trong cửa sổ và trước khi tham gia nếu có, lấy lời mở sớm nhất. Người chưa mở gắn với lời giao hợp lệ sớm nhất để vẫn có mẫu số. Hòa thời gian thì chọn theo thứ tự mã lời mời. Mỗi người chỉ thuộc một người giới thiệu trên toàn chuỗi; không dùng quy thuộc này thay đơn vị phân nhóm thử nghiệm |
| Định danh và loại trùng | Dùng mã tài khoản nội bộ để nhận diện người mới; khử trùng sự kiện theo `event_id`. Chưa nối được danh tính thì giữ nhóm “chưa xác định”, không gọi lượt nhấp là người mới |
| Đường khép vòng | Theo dõi riêng người được mời đã kích hoạt rồi chủ động chia sẻ một công việc khác cho người chưa dùng sản phẩm. Đây là bằng chứng về hành vi lặp lại, chưa mặc định mọi người mới có cùng K_A |
| Đọc dữ liệu | Chờ đủ 14 ngày hành động, tối đa bảy ngày kích hoạt và hai ngày cho sự kiện đến trễ theo giả định vận hành; với cohort chung D0, đọc kết quả kích hoạt từ D23 |

**Luồng nghiệm thu Given–When–Then:**

| Mã | Given: điều kiện | When: hành động | Then: kết quả phải có |
|---|---|---|---|
| AC1 | Người gửi có quyền chia sẻ công việc | Chủ động chọn người nhận và xác nhận quyền | Chỉ tạo lời mời trong phạm vi đó; ghi mã lời mời và nguồn, không ghi nội dung công việc vào log phân tích |
| AC2 | Người nhận chưa có tài khoản, lời mời còn hiệu lực và đã xác minh đúng người | Mở rồi tham gia trong cửa sổ | Hiện ngữ cảnh được phép và cấp đúng quyền; ghi nối lời mời với tài khoản mới |
| AC3 | Thành viên mới tham gia hợp lệ | Đóng góp và được một thành viên khác phản hồi trong bảy ngày | Ghi một kết quả kích hoạt duy nhất, gắn về một người giới thiệu theo quy tắc trên |
| AC4 | Người nhận đã có tài khoản | Tham gia thêm không gian làm việc | Ghi nhận mở rộng cộng tác, không tăng số người dùng mới của loop thu hút |
| AC5 | Lời mời đã bị thu hồi, hết hạn hoặc người mở không đúng người nhận | Mở liên kết | Không lộ nội dung riêng tư; thông báo cần lời mời hợp lệ và không ghi nhận tham gia thành công |
| AC6 | Một sự kiện kích hoạt đã được xử lý | Nhận lại cùng `event_id` | Không tăng tử số lần nữa; vẫn giữ khả năng kiểm tra nguồn sự kiện trùng |

### 10.3. Bản đọc kết quả và quyết định tiếp theo

Từ đầu vào đã chốt, báo cáo kích hoạt nền là:

| Chỉ số | Cách tính | Kết quả và diễn giải |
|---|---|---|
| i | 2.000 / 1.000 | 2 người nhận mới hợp lệ trên mỗi người bắt đầu |
| pₒ; pⱼ; pₐ | 1.000 / 2.000; 400 / 1.000; 200 / 400 | 50%; 40%; 50%, với mẫu số có điều kiện thống nhất |
| K_A | 200 / 1.000 | 0,20 người mới đã kích hoạt trên mỗi người bắt đầu trong cửa sổ |
| Hành vi khép vòng | Người mới đã kích hoạt rồi tự tạo chia sẻ hợp lệ | Chưa có số liệu; chưa được kết luận vòng tự duy trì chỉ từ 200 người kích hoạt |
| Tác động tăng thêm | Chênh lệch so với đối chứng hợp lệ | Chưa được đo; 200 là số quy thuộc, không phải 200 người tăng thêm đã được chứng minh |

PM ưu tiên kiểm chứng phương án A ở mục 7: làm rõ ngữ cảnh và giảm ma sát tham gia. Con số 300 người là dự báo theo giả định, không được trình bày thành kết quả ra mắt. Trước thử nghiệm, nhóm dữ liệu chốt cỡ mẫu, thời gian và mức cải thiện đáng để triển khai; không dùng riêng cohort 1.000 người nền để suy ra thử nghiệm đã đủ lực thống kê.

Do thành viên cùng không gian làm việc tác động lẫn nhau, thiết kế ban đầu cân nhắc ngẫu nhiên theo không gian làm việc và đo ảnh hưởng chéo giữa các không gian. Chỉ số quyết định là người mới đã kích hoạt trên mỗi người bắt đầu; chỉ số bảo vệ gồm khiếu nại trên số người nhận lời mời và số sự cố truy cập sai quyền. Nếu phát hiện lộ nội dung trái phép, tạm dừng thử nghiệm để xử lý dù chỉ số kích hoạt tăng. Nếu dữ liệu chưa chín hoặc chưa kiểm soát được ảnh hưởng chéo, giữ trạng thái “chưa kết luận”. Dữ liệu chất lượng sau 30 ngày cần một cửa sổ trưởng thành riêng trước quyết định mở rộng dài hạn.

### 10.4. Vì sao chọn thiết kế này và xử lý biên

1. **Giữ mẫu số cố định, gồm cả người không mời:** tránh việc chỉ lấy người đã gửi lời mời khiến K_A cao giả và khó so sánh giữa các phương án làm thay đổi hành vi chia sẻ.
2. **Lấy phối hợp có phản hồi làm kích hoạt:** phản ánh nhu cầu gốc tốt hơn đăng ký; đồng thời vẫn phải kiểm chứng quan hệ với giữ chân, không coi định nghĩa đo là bằng chứng giá trị tuyệt đối.
3. **Tách quyền truy cập khỏi mục tiêu tăng trưởng:** lời mời không hợp lệ không được bỏ kiểm tra để tăng chuyển đổi. Trải nghiệm dễ hơn chỉ có ích khi không làm người gửi mất kiểm soát công việc.
4. **Tách quy thuộc, tăng thêm và khép vòng:** một báo cáo có thể đếm đúng người được mời nhưng chưa chứng minh tác động nhân quả hoặc khả năng họ tạo lượt mới; ba kết luận cần ba loại bằng chứng tương ứng.

**Nhánh biên:** cùng một người mở lời mời của Lan rồi của Minh trước khi đăng ký. Hệ thống khử trùng theo tài khoản và quy thuộc cho lời mở hợp lệ sớm nhất, không cộng một người cho cả hai. Nếu người đó kích hoạt sau hạn bảy ngày, giữ sự kiện trong phân tích độ trễ nhưng không thêm vào K_A đã định nghĩa. Nếu log tới sau D23 vượt giả định hai ngày, đánh dấu báo cáo cần cập nhật, điều tra độ trễ rồi đọc lại; không thay cửa sổ chỉ để cứu kết quả.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Vẽ “dùng → hài lòng → tăng trưởng → dùng” | Không chỉ ra ai tạo đầu vào hay động lực hành động; vòng không kiểm chứng được | Thay bằng người cộng tác → chia sẻ công việc → đồng nghiệp nhận giá trị → tự chia sẻ công việc mới; ghi giả định ở từng cạnh |
| Ép cấp danh bạ hoặc gửi lời mời mới cho nhận giá trị | Ưu tiên số lượng ngắn hạn, gây phiền và hủy niềm tin | Cho nhận giá trị cốt lõi trước; chia sẻ chủ động theo ngữ cảnh, có từ chối và giới hạn quyền rõ ràng |
| Tối đa lời mời, trang nội dung hoặc đăng ký riêng lẻ | Bước sau có thể giảm chất lượng, làm đầu ra toàn vòng không tăng | Sai: B tăng gấp đôi lời mời nên thắng. Đúng: so K_A, giữ chân và khiếu nại; B trong mục 7 vẫn chỉ đạt 0,20 |
| Coi mọi lượt giới thiệu là người mới tăng thêm | Một người có nhiều lời mời, từng dùng hoặc vốn sẽ đăng ký; quy thuộc bị nhầm với nhân quả | Khử trùng và loại tài khoản cũ trước; dùng đối chứng hợp lệ để ước lượng tăng thêm, không lấy kết quả quy thuộc thay thế |
| Bỏ qua nguồn khởi động | Vòng chưa có đầu vào thì không sinh đầu ra; đánh giá quá cao khả năng tự tái tạo | Ghi riêng cohort được tuyển, nội dung mẫu hoặc ngân sách ngoài loop; sau đó đo phần đầu vào mới thực sự do lượt trước tạo ra |
| Quên giới hạn và chi phí | Nội dung cần kiểm duyệt, cộng tác cần hỗ trợ và quản trị quyền, ưu đãi dễ bị lạm dụng; mở rộng có thể gây lỗ hoặc mất an toàn | Thêm chỉ số chi phí phục vụ, gian lận, độ trùng mạng quan hệ và kiểm tra quyền vào điều kiện mở rộng |
| So hệ số khác cửa sổ hoặc chốt cohort chưa đủ tuổi | Người tham gia muộn chưa có cơ hội kích hoạt; thay mẫu số làm so sánh sai | Khóa định nghĩa, đợi đủ thời gian và sự kiện đến trễ; tách K kích hoạt với K giữ chân thay vì so trực tiếp |

## Bài thực hành

Bốn bài dưới đây độc lập; số liệu của bài này không dùng làm đầu vào cho bài khác.

### Bài 1. Nhận diện cạnh khép vòng

Một ứng dụng học nhóm có chuỗi quan sát: quảng cáo → trang giới thiệu → đăng ký → tạo bộ thẻ cá nhân → ôn tập. Nhóm đề xuất thêm chức năng chia sẻ bộ thẻ; người nhận có thể học một bộ thẻ rồi tự tạo và chia sẻ bộ khác. Chưa có dữ liệu về hành vi người nhận.

**Đầu ra yêu cầu:** xác định phần funnel hiện tại, vẽ một loop đề xuất ít nhất năm bước bằng chữ hoặc Mermaid, và nêu hai giả định cần kiểm chứng. Không được coi việc có nút chia sẻ là bằng chứng loop đã hoạt động.

### Bài 2. So tác động toàn vòng

Một cohort độc lập gồm 800 người đã kích hoạt, có trung bình 1,5 người nhận mới hợp lệ mỗi người bắt đầu, kể cả người không mời ai. Tỷ lệ mở là 60%, tham gia trên số mở là 50%, kích hoạt trên số tham gia là 40%. Mọi người nhận đã loại trùng, các cửa sổ giống nhau và đã đủ thời gian theo dõi. Phương án giảm bước tham gia được dự báo làm tỷ lệ tham gia tăng lên 60% nhưng tỷ lệ kích hoạt trên số tham gia giảm còn 25%; các yếu tố khác giữ nguyên.

**Đầu ra yêu cầu:** tính K_A và số người mới đã kích hoạt hiện tại, tính dự báo của phương án mới, rồi viết kết luận ưu tiên kiểm chứng trong hai câu, phân biệt dự báo với bằng chứng thực nghiệm.

### Bài 3. Loại trùng và cửa sổ biên

Có 10 người giới thiệu đủ điều kiện, cùng bắt đầu D0; mẫu số luôn là 10. Một người mới được quy thuộc cho lời mời hợp lệ đã mở sớm nhất trước khi tham gia. Để tính vào K_A, phải tham gia trước D14 và kích hoạt không muộn hơn bảy ngày sau tham gia. Các mốc dưới đây tính theo số ngày từ D0; đến D23 đã nhận đủ log, không còn danh tính chưa xác định.

| Người nhận | Dữ kiện đã nối được theo tài khoản |
|---|---|
| Q1, tài khoản mới | Lời mời A được tạo D1, mở D3; lời mời B được tạo D2, mở D2; cả hai hợp lệ. Tham gia D4, kích hoạt D9 |
| Q2, tài khoản đã tồn tại trước D0 | Mở lời mời D2, tham gia thêm nhóm D3, đạt sự kiện giá trị D5 |
| Q3, tài khoản mới | Mở lời mời D12, tham gia D13, kích hoạt D22 |
| Q4, tài khoản mới | Mở lời mời D12, tham gia D14,5, kích hoạt D16 |
| Bản ghi lặp của Q1 | Cùng `event_id` với sự kiện kích hoạt D9 đã có |

**Đầu ra yêu cầu:** lập bảng tính/không tính và lý do cho từng dòng, chỉ ra Q1 thuộc lời mời nào, tính K_A cuối cùng. Giải thích vì sao ở D16 chưa được khẳng định kết quả cuối cho toàn cohort này khi còn thành viên trong hạn chờ kích hoạt.

### Bài 4. Thiết kế kiểm chứng một vòng nội dung

Một sản phẩm giả định giúp người quản lý nhóm tạo và chia sẻ mẫu họp. Trong một cohort đã có đủ thời gian theo dõi:

- 400 tác giả hoạt động tạo trung bình 3 mẫu trên mỗi tác giả trong 30 ngày.
- 60% số mẫu đạt tiêu chí chất lượng và được phép công khai.
- Mỗi mẫu công khai đạt chuẩn mang lại trung bình 10 người xem mới, đã loại trùng trên toàn cohort và quy thuộc mỗi người cho một mẫu.
- 5% người xem mới trở thành tác giả đã tạo được một mẫu đạt chuẩn trong cửa sổ theo dõi quy định.
- 50% các tác giả mới đó tiếp tục hoạt động ở kỳ kế tiếp.

Nhóm đề xuất bỏ kiểm tra chất lượng để tăng số mẫu công khai. Chưa có dữ liệu về tác động của đề xuất này lên lượng xem hoặc hành vi tạo mẫu.

Hãy làm bốn việc:

1. Vẽ vòng lặp và chỉ ra cạnh nào cần thêm bằng chứng về quan hệ nhân quả.
2. Tính số tác giả mới đã tạo mẫu đạt chuẩn, hệ số tạo tác giả mới và số tác giả mới còn hoạt động kỳ sau.
3. Giải thích vì sao chưa thể kết luận bỏ kiểm tra chất lượng sẽ tăng trưởng tốt hơn.
4. Đề xuất một thử nghiệm, một chỉ số kết quả và hai chỉ số bảo vệ.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

Funnel quan sát là quảng cáo → trang giới thiệu → đăng ký → tạo bộ thẻ → ôn tập. Chưa có cạnh đưa đầu ra quay thành đầu vào mới. Loop đề xuất: người học đã tạo được bộ thẻ có ích → chủ động chia sẻ → người học mới khám phá → học được kiến thức nhờ bộ thẻ → tạo bộ thẻ khác → chia sẻ cho người học tiếp theo.

Hai giả định cần kiểm chứng là người nhận học được giá trị đủ để trở thành người tạo bộ thẻ, và họ có động lực chia sẻ nội dung đạt chất lượng cho người mới. Có thể quan sát cohort người nhận và phỏng vấn người không tạo tiếp; cần đối chứng nếu muốn ước lượng phần tăng thêm. Nút chia sẻ chỉ cho phép hành động, không chứng minh động lực hay chất lượng đầu ra.

### Bài 2

- Hiện tại: K_A = 1,5 × 0,60 × 0,50 × 0,40 = 0,18; đầu ra = 800 × 0,18 = **144 người**.
- Dự báo mới: K_A = 1,5 × 0,60 × 0,60 × 0,25 = 0,135; đầu ra = 800 × 0,135 = **108 người**.
- Tỷ lệ tham gia tăng nhưng dự báo toàn vòng giảm 36 người, tương đương 25% so với nền; chưa nên ưu tiên mở rộng chỉ vì bước tham gia đẹp hơn. Nên kiểm tra lý do người mới không đạt giá trị và thử thay đổi có đối chứng, bởi các tỷ lệ mới chỉ là giả định chứ chưa chứng minh thiết kế gây giảm 36 người.

### Bài 3

| Dòng | Tính vào người mới đã kích hoạt? | Lý do |
|---|---|---|
| Q1 | Có, một người, quy thuộc B | D2 là lần mở hợp lệ sớm nhất; tham gia D4 và kích hoạt sau năm ngày, vẫn trong hạn |
| Q2 | Không | Đây là mở rộng sử dụng của tài khoản cũ, không phải người dùng mới |
| Q3 | Không | Tham gia đúng cửa sổ nhưng kích hoạt sau chín ngày; hạn theo định nghĩa là D20 |
| Q4 | Không | Tham gia D14,5, ngoài cửa sổ kết thúc trước D14; kích hoạt nhanh sau đó không cứu được điều kiện đầu vào |
| Bản ghi lặp Q1 | Không thêm lần nữa | Cùng `event_id` và cùng tài khoản; đếm thêm sẽ làm tăng sai tử số |

K_A = 1 / 10 = **0,10**. Không dùng thời điểm tạo lời mời để đổi Q1 sang A vì đề đã khóa quy tắc theo lần mở. Ở D16, Q3 vẫn còn cơ hội hợp lệ đến D20 và các thành viên tham gia muộn trong cửa sổ có thể chưa hết bảy ngày; kết luận cuối lúc đó sẽ thiên lệch về người hoàn tất sớm.

### Bài 4

Vòng lặp dự kiến là:

```text
Tác giả hoạt động → Mẫu có ích được công khai → Người mới khám phá
→ Người xem tạo được mẫu đạt chuẩn → Tác giả mới có thể đóng góp tiếp
```

Cần kiểm chứng người xem thực sự trở thành tác giả nhờ giá trị mẫu mang lại, cũng như khả năng tác giả mới lặp lại hành vi sản xuất và phân phối. Việc đến từ một trang mẫu chưa đủ chứng minh tính tăng thêm.

Phép tính theo dữ kiện:

```text
Mẫu được tạo = 400 × 3 = 1.200 mẫu
Mẫu công khai đạt chuẩn = 1.200 × 0,60 = 720 mẫu
Người xem mới đã loại trùng = 720 × 10 = 7.200 người
Tác giả mới đã tạo mẫu đạt chuẩn = 7.200 × 0,05 = 360 người
Hệ số tạo tác giả mới = 360 / 400 = 0,90
Tác giả mới còn hoạt động kỳ sau = 360 × 0,50 = 180 người
```

Nếu đích đo là tác giả mới còn hoạt động kỳ sau, hệ số theo đích đó là 180 / 400 = 0,45. Không so sánh 0,90 của một phương án với 0,45 của phương án khác rồi kết luận chất lượng vòng khác nhau; hai số dùng hai định nghĩa đầu ra.

Không thể chỉ thay 60% bằng 100% rồi giữ nguyên mọi tỷ lệ khác để ra quyết định. Nội dung yếu hơn có thể ít được xem, làm người xem mất tin tưởng hoặc tăng gánh nặng kiểm duyệt. Ngược lại, quy trình duyệt cũng có thể đang chặn nhầm nội dung hữu ích. Cả hai đều là giả thuyết.

Một thử nghiệm hợp lý là hỗ trợ tác giả cải thiện mẫu trước khi gửi duyệt, thay vì bỏ ngay tiêu chuẩn công khai. Kết quả chính có thể là số tác giả mới còn hoạt động kỳ sau trên mỗi tác giả ban đầu trong nhóm thử nghiệm, với cùng cửa sổ theo dõi. Hai chỉ số bảo vệ là tỷ lệ người xem báo mẫu không hữu ích và thời gian kiểm duyệt trên mỗi mẫu đạt chuẩn. Cần kiểm soát việc cùng một người xem tiếp xúc nội dung của nhiều nhóm và chờ đủ kỳ trước khi kết luận về giữ chân.

Đơn vị phân nhóm cần bao được nguồn nội dung và đường phân phối liên quan, không mặc định tách từng người xem là đủ. Trước khi chạy, chốt cỡ mẫu, mức cải thiện có ý nghĩa và ngưỡng bảo vệ theo nền thực tế; nếu còn phơi nhiễm chéo không kiểm soát được thì ghi rõ giới hạn, không kết luận nhân quả chỉ từ dashboard. Bản thiết kế đạt yêu cầu khi nối được can thiệp → chất lượng nội dung → người mới đạt giá trị → người đóng góp quay lại, thay vì chỉ tăng lượng xuất bản.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một funnel có chuyển đổi tốt vẫn có thể cần liên tục mua đầu vào từ bên ngoài?
2. Một chương trình giới thiệu có thưởng có luôn tạo hiệu ứng mạng không? Vì sao?
3. Điều kiện về mẫu số nào phải đúng khi nhân các tỷ lệ mở, tham gia và kích hoạt?
4. K_A nhỏ hơn 1 có đồng nghĩa nên bỏ loop ngay không? Khi nào tổng N₀ / (1 − K_A) không còn dùng được?
5. Vì sao chỉ xem thời gian hoàn tất của người đã thành công có thể gây hiểu sai tốc độ vòng?
6. Loại trùng, đo khép vòng và thử nghiệm đối chứng trả lời ba câu hỏi khác nhau như thế nào?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Funnel mô tả chuyển đổi trong một chuỗi đã chọn, không mặc định đầu ra tạo thêm đầu vào. Nếu không có cơ chế chia sẻ, nội dung, tái đầu tư hay một đường tái tạo phù hợp, nguồn đầu vào vẫn phụ thuộc bên ngoài dù ít người rơi rụng.
2. Không. Phần thưởng có thể khuyến khích giới thiệu khách hàng mới, nhưng hiệu ứng mạng đòi hỏi giá trị người dùng nhận tăng nhờ những người tham gia phù hợp hoặc tương tác giữa họ; một công cụ cá nhân có thêm khách hàng chưa chắc hữu ích hơn cho người cũ.
3. Mỗi tỷ lệ phải có mẫu số là tập đầu ra đủ điều kiện của bước trước trong cùng cohort, quy tắc định danh và cửa sổ. Nếu tỷ lệ mở tính trên lời mời nhưng tỷ lệ tham gia tính trên phiên bất kỳ, phép nhân không còn mô tả một đường chuyển đổi nhất quán.
4. Không nhất thiết; loop có thể bổ trợ nguồn khác với chi phí và chất lượng tốt. Tổng chuỗi chỉ áp dụng cho mô hình mỗi người bắt đầu một lượt, K_A cố định dưới 1, không trùng và không thêm nguồn ngoài; K_A từ 1 trở lên hoặc điều kiện thay đổi thì không dùng công thức đó để dự báo thực tế.
5. Người chưa hoàn tất, người bỏ cuộc và cohort còn non đã bị loại khỏi tập đo, nên vòng có vẻ nhanh quá mức. Cần kèm phân bố, tỷ lệ hoàn tất theo mốc và cohort đã trưởng thành, không chỉ trung vị của người thành công.
6. Loại trùng trả lời “có bao nhiêu người duy nhất được ghi nhận?”. Đo khép vòng trả lời “người đầu ra có thực sự tạo hành động cho lượt kế tiếp không?”. Đối chứng hợp lệ giúp ước lượng “bao nhiêu kết quả tăng thêm do can thiệp?”, vì ghi nhận nguồn không tự chứng minh nhân quả.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ ra được vấn đề người dùng, phân khúc và hành động tạo giá trị, không chỉ mục tiêu tăng đăng ký.
- [ ] Sơ đồ có đầu ra cụ thể và cạnh giải thích cách đầu ra trở thành đầu vào đủ điều kiện mới.
- [ ] Tách được funnel từng bước khỏi kết quả toàn vòng, không lấy số lời mời làm kết quả cuối.
- [ ] Khóa đơn vị phân tích, cohort đầu vào và mẫu số gồm cả người không thực hiện lời mời.
- [ ] Định nghĩa người mới, định danh nối sự kiện, quy thuộc nhiều lời mời và khử trùng tài khoản/sự kiện đã được thử với dữ liệu biên.
- [ ] Mỗi tỷ lệ có mẫu số điều kiện rõ ràng; K_A và số tuyệt đối tính khớp cùng cửa sổ.
- [ ] Đã chờ đủ thời gian hành động, kích hoạt và sự kiện đến trễ; giữ chân được báo trong cửa sổ riêng phù hợp nhịp dùng.
- [ ] Không dùng K_A hay tổng chuỗi lý tưởng hóa như dự báo vô hạn hoặc số người hoạt động đồng thời.
- [ ] Lời mời thu hồi, hết hạn, tài khoản cũ và kích hoạt muộn có kết quả xử lý rõ; không mở quyền trái phép để cải thiện chuyển đổi.
- [ ] Có giả thuyết bác bỏ được, đối chứng, đơn vị phân nhóm phù hợp và đánh giá ảnh hưởng chéo trước kết luận tăng thêm.
- [ ] Chốt chỉ số chất lượng, chi phí, khiếu nại và điều kiện dừng/mở rộng trước thử nghiệm; không thay tiêu chuẩn sau khi xem kết quả.
- [ ] Log phân tích chỉ chứa trường cần thiết, không chứa nội dung công việc hay địa chỉ liên hệ thô chỉ để đếm loop.

## Kết luận

Funnel giúp tìm nơi người dùng rơi rụng; growth loop giải thích cách giá trị tạo ra đầu vào mới. Thiết kế tốt cần cả hai: một cơ chế khép vòng có động lực thật và những bước chuyển đổi được đo nhất quán.

Trước khi đưa một sáng kiến tăng trưởng vào lộ trình, hãy chỉ ra đầu ra được tái sử dụng, người nhận giá trị, định nghĩa đầu vào mới, thời gian hoàn thành vòng và giới hạn chất lượng. Sau ra mắt, dùng dữ liệu để kiểm chứng từng giả định, không dùng hình vẽ vòng tròn thay cho bằng chứng.

## Tài liệu tham khảo

1. [Amplitude — Mastering Engagement, Product Analytics Playbook Volume 2](https://info.amplitude.com/rs/138-CDN-550/images/Mastering_Engagement_Playbook_02_26_19_Amplitude.pdf). Tra cứu mục “Why loops matter” trong chương 3 và các phần về trao đổi giá trị, kích hoạt, engagement loop; dùng để phân biệt lặp lại có giá trị với việc chỉ kéo người dùng quay lại.
2. [Amplitude Docs — Build a funnel analysis](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-build). Tra cứu cách chọn sự kiện, thứ tự và phân khúc để định nghĩa đường chuyển đổi; hỗ trợ phân tích funnel nằm trong một mắt xích của growth loop.
3. [Microsoft Research — Patterns of Trustworthy Experimentation: Pre-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/). Tra cứu giả thuyết có thể bác bỏ, bộ chỉ số, lựa chọn đơn vị ngẫu nhiên và ảnh hưởng mạng giữa người cộng tác khi kiểm chứng cải tiến loop.
