# Phân biệt vanity metrics, actionable metrics và chỉ số bảo vệ

> **Trọng tâm bài học:** Phân biệt số liệu chỉ làm báo cáo trông đẹp với chỉ số giúp kiểm chứng giả thuyết và chỉ số giới hạn đánh đổi. **Nguyên tắc cốt lõi:** Chỉ diễn giải kết quả khi đã rõ đối tượng đo, cửa sổ thời gian và quy tắc quyết định; chỉ số chính tăng không cho phép bỏ qua một chỉ số bảo vệ đang vi phạm.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận ra khi nào một số liệu chỉ tạo cảm giác sản phẩm đang tiến bộ.
- Chuyển một con số báo cáo thành chỉ số gắn với giả thuyết và quyết định sản phẩm.
- Chọn chỉ số bảo vệ để việc tối ưu một mục tiêu không làm hỏng trải nghiệm, niềm tin hoặc tính bền vững của sản phẩm.
- Đọc một kết quả có tín hiệu trái chiều và đề xuất hành động tiếp theo có căn cứ.
- Tính chênh lệch điểm phần trăm và thay đổi tương đối, đồng thời xử lý cohort chưa đủ thời gian hoặc dữ liệu đo bị thiếu.

Trong quản lý sản phẩm, số liệu phục vụ việc xác định đúng vấn đề, kiểm chứng giả thuyết, ưu tiên giải pháp và điều chỉnh hướng phát triển. Một bảng điều khiển tăng đều chưa đủ chứng minh người dùng nhận được thêm giá trị. Điều quan trọng là nhóm hiểu con số đang đại diện cho điều gì và sẽ quyết định khác đi như thế nào khi nó thay đổi.

## 1. Ba khái niệm, ba câu hỏi khác nhau

| Khái niệm | Câu hỏi cần trả lời | Dấu hiệu nhận biết | Ví dụ |
|---|---|---|---|
| **Vanity metric**, thường gọi là chỉ số phù phiếm | Con số có khiến kết quả trông ấn tượng nhưng không giúp chọn hành động? | Thiếu mẫu số, bối cảnh, liên hệ với giá trị hoặc quy tắc quyết định | Báo cáo tổng lượt tải để tuyên bố onboarding tốt hơn |
| **Actionable metric**, chỉ số có thể dẫn tới hành động | Kết quả này giúp kiểm chứng giả thuyết nào và thay đổi quyết định gì? | Có định nghĩa, nhóm đo, thời gian, điểm so sánh và hành động dự kiến | Tỷ lệ workspace mới đạt hành vi cộng tác có ý nghĩa trong bảy ngày |
| **Guardrail metric**, chỉ số bảo vệ | Khi tối ưu mục tiêu chính, điều gì không được xấu đi quá giới hạn? | Gắn với rủi ro cụ thể, có ngưỡng hoặc biên chấp nhận và cách xử lý | Tỷ lệ workspace có khiếu nại về lời mời không mong muốn |

Hai khái niệm đầu mô tả **mức hữu ích của cách sử dụng chỉ số**. Khái niệm thứ ba mô tả **vai trò bảo vệ trong một quyết định**. Vì vậy, đây không phải ba ngăn hoàn toàn tách biệt.

Chỉ số bảo vệ tốt cũng phải dẫn được tới hành động. Ngược lại, một chỉ số được đặt tên là “bảo vệ” nhưng không ai biết phải làm gì khi nó xấu đi vẫn là một thiết kế đo lường yếu.

### Một số liệu có thể đổi vai trò

Giả sử nhóm đo “số lượt mời thành viên”:

- Nếu chỉ khoe tổng lượt mời tăng, nó dễ trở thành vanity metric.
- Nếu dùng để tìm bước người dùng bị kẹt trong luồng cộng tác, nó có thể là chỉ số chẩn đoán hữu ích.
- Nếu thử nghiệm một cách mời mới, tỷ lệ lời mời được người nhận chấp nhận có thể giúp kiểm chứng giả thuyết về chất lượng lời mời.
- Nếu giới hạn số lời mời không mong muốn trên mỗi workspace, một phép đo liên quan tới lời mời có thể đóng vai trò bảo vệ.

Không nên phân loại máy móc rằng “số đếm luôn vô nghĩa” hay “tỷ lệ luôn tốt”. Tổng số đơn hàng hoàn tất có thể rất hữu ích khi quyết định năng lực vận hành. Một tỷ lệ chuyển đổi cũng có thể gây hiểu lầm nếu nhóm cố tình loại khỏi mẫu số những người gặp lỗi.

## 2. Nhận diện vanity metrics trong báo cáo sản phẩm

Vanity metric thường trả lời “chúng ta có vẻ lớn đến đâu” tốt hơn câu hỏi “người dùng đã giải quyết vấn đề tốt hơn chưa”. Các biểu hiện thường gặp gồm:

### 2.1. Số tích lũy che mất diễn biến gần đây

Tổng tài khoản từng đăng ký thường tăng dù người dùng mới đang giảm và người dùng cũ đã rời đi. Nó có thể hữu ích để mô tả quy mô lịch sử, nhưng không đủ để đánh giá sức khỏe sử dụng hiện tại.

Cần hỏi thêm:

- Trong khoảng thời gian nào số tài khoản mới được tạo?
- Bao nhiêu tài khoản thuộc nhóm người dùng mục tiêu?
- Bao nhiêu người thực hiện hành vi mang lại giá trị?
- Những người đăng ký gần đây có quay lại không?

### 2.2. Tử số tăng nhưng cơ hội tiếp xúc tăng nhanh hơn

Một trang sản phẩm có 1.000 lượt đăng ký tháng trước và 1.200 lượt tháng này. Nếu lượt truy cập đủ điều kiện tăng từ 10.000 lên 20.000 thì:

```text
Tỷ lệ đăng ký tháng trước = 1.000 / 10.000 = 10%
Tỷ lệ đăng ký tháng này   = 1.200 / 20.000 = 6%

Số đăng ký tăng 20%, nhưng tỷ lệ đăng ký giảm 4 điểm phần trăm.
```

Không thể chỉ từ đây khẳng định trải nghiệm đăng ký kém hơn. Nguồn truy cập có thể đã đổi. Tuy nhiên, kết luận “luồng mới hiệu quả hơn vì có thêm đăng ký” chưa được dữ liệu này hỗ trợ.

### 2.3. Đo hoạt động thay cho giá trị

Thời gian trong ứng dụng tăng có thể do người dùng thích sản phẩm hơn, nhưng cũng có thể vì họ khó tìm nút cần dùng. Số lượt xem trang trợ giúp tăng có thể thể hiện nội dung dễ tìm hơn hoặc sản phẩm phát sinh nhiều lỗi hơn.

Để diễn giải, hãy đặt số liệu cạnh công việc người dùng muốn hoàn thành. Với công cụ nộp báo cáo chi phí, hoàn tất đúng nhanh hơn thường phù hợp hơn với nhu cầu so với ở lại lâu hơn.

### 2.4. Trung bình che mất nhóm bị tổn hại

Tỷ lệ hoàn thành chung có thể tăng do tỷ trọng người dùng có kinh nghiệm lớn hơn, trong khi người mới ở mọi phân khúc đều hoàn thành kém hơn. Khi thành phần mẫu thay đổi, cần so các nhóm tương đồng thay vì chỉ nhìn số tổng hợp.

Phân tách nên theo giả thuyết đã có lý do, chẳng hạn người mới và người cũ, loại thiết bị hoặc kênh thu hút. Không liên tục tìm một nhóm nhỏ có kết quả đẹp để biện minh cho quyết định đã chọn.

### 2.5. Không dẫn tới quyết định khác nhau

Hỏi người sở hữu báo cáo:

> Nếu chỉ số này tăng, giảm hoặc không đổi, chúng ta sẽ làm gì khác nhau?

Nếu cả ba trường hợp đều dẫn đến “tiếp tục như cũ”, chỉ số có thể đang được dùng như vật trang trí. Nó vẫn có thể là thông tin mô tả cần lưu, nhưng không nên chiếm vị trí của bằng chứng ra quyết định.

## 3. Điều gì làm một chỉ số trở nên actionable?

Một chỉ số có khả năng dẫn tới hành động cần đủ thông tin để người khác đo lại, so sánh và biết nó liên quan thế nào tới lựa chọn sản phẩm.

### 3.1. Bắt đầu từ giả thuyết, không bắt đầu từ dashboard

Một chuỗi lập luận hữu ích:

```mermaid
flowchart TD
    P["Vấn đề của người dùng"] --> H["Giả thuyết về nguyên nhân"]
    H --> T["Thay đổi sản phẩm"]
    T --> B["Hành vi kỳ vọng"]
    B --> V["Giá trị kỳ vọng"]
    V --> M["Chỉ số chính, chẩn đoán và bảo vệ"]
    M --> Q{"Dữ liệu đủ tin cậy và guardrail đạt?"}
    Q -->|Không| R["Giữ phạm vi an toàn, điều tra hoặc bổ sung dữ liệu"]
    Q -->|Có| D["Đánh giá lợi ích, độ bất định và chi phí để quyết định"]
    R --> H
```

Ví dụ với công cụ quản lý công việc cho nhóm nhỏ:

- **Vấn đề:** người tạo workspace không đưa được đồng đội vào công việc đầu tiên.
- **Giả thuyết:** họ chưa thấy lúc nào nên mời và người nhận chưa hiểu lý do tham gia.
- **Thay đổi:** đưa lời mời vào lúc phân công tác vụ đầu tiên, kèm ngữ cảnh tác vụ.
- **Hành vi kỳ vọng:** đồng đội thật tham gia và hoàn tất công việc.
- **Giá trị kỳ vọng:** nhóm bắt đầu cộng tác, thay vì chỉ một người tạo danh sách rồi bỏ dở.
- **Phép đo:** tỷ lệ workspace mới đạt mốc cộng tác trong bảy ngày.

Phép đo này gần với giả thuyết hơn tổng lượt mở màn hình mời. Tuy vậy, mốc cộng tác vẫn là đại diện cho giá trị, chưa phải bằng chứng đầy đủ về việc sản phẩm được duy trì sử dụng lâu dài.

### 3.2. Định nghĩa phép đo đủ chặt

Một “hợp đồng chỉ số” nên trả lời các câu hỏi sau:

| Thành phần | Câu hỏi cần làm rõ |
|---|---|
| Mục đích | Phép đo hỗ trợ quyết định nào? |
| Đơn vị phân tích | Người dùng, tài khoản, workspace, phiên hay đơn hàng? |
| Tử số | Chính xác điều kiện nào được tính là thành công? |
| Mẫu số | Ai có cơ hội thành công và được đưa vào phép đo? |
| Cửa sổ thời gian | Đo trong bao lâu, tính từ mốc nào, theo múi giờ nào? |
| Nhóm đo | Điều kiện đủ, loại trừ, phiên bản sản phẩm và nguồn người dùng nào? |
| Dữ liệu | Sự kiện và thuộc tính nào chứng minh hành vi? Khử trùng lặp ra sao? |
| Điểm so sánh | Nhóm đối chứng, cohort trước hay mục tiêu đã thống nhất? |
| Diễn giải | Tăng hay giảm là tốt, mức thay đổi nào đáng quan tâm? |
| Hành động | Ai quyết định tiếp tục, sửa, dừng hoặc thu thập thêm dữ liệu? |

Ví dụ định nghĩa:

```text
Tên: Tỷ lệ kích hoạt cộng tác trong 7 ngày (A7)

Đơn vị: workspace mới đủ điều kiện.
Mốc bắt đầu: thời điểm workspace được tạo, dùng UTC.
Cửa sổ: [thời điểm tạo, thời điểm tạo + 7 × 24 giờ).

Tử số:
Số workspace có ít nhất hai tài khoản thành viên khác nhau,
trong đó ít nhất một thành viên không phải người tạo đã hoàn tất
ít nhất một tác vụ không phải tác vụ mẫu trong cửa sổ trên.

Mẫu số:
Tất cả workspace mới đủ điều kiện trong cohort, đã có đủ cửa sổ 7 ngày.

Loại trừ:
Workspace nội bộ, thử nghiệm và gian lận theo quy tắc đã chốt trước.

Công thức: A7 = tử số / mẫu số × 100%.
Mỗi workspace chỉ đóng góp tối đa một lần vào tử số và mẫu số.
```

Hai tài khoản khác nhau chưa chắc là hai con người khác nhau. Nhóm cần quy tắc nhận diện tài khoản thử, bot và tự tạo thêm tài khoản, đồng thời nêu giới hạn của phép đo. Không tự ý thu thập thêm dữ liệu nhạy cảm để làm cho chỉ số trông chính xác hơn.

### 3.3. Gắn với một quyết định có thể thực hiện

Chỉ số actionable không bắt buộc phải do một người kiểm soát hoàn toàn. Nó cần đủ gần với phạm vi ảnh hưởng của nhóm để giúp chọn bước tiếp theo.

Ví dụ:

- A7 thấp riêng ở bước người nhận mở lời mời: xem lại nội dung hoặc khả năng truy cập lời mời.
- Người nhận tham gia nhưng không có việc để làm: kiểm chứng lại cách tạo và phân công tác vụ.
- A7 tăng nhưng sử dụng các tuần sau không tăng: kiểm tra xem mốc kích hoạt có quá dễ hoặc không phản ánh giá trị bền vững.

Các quan sát này hướng dẫn điều tra. Chúng chưa tự chứng minh nguyên nhân. Phỏng vấn, kiểm tra luồng thực tế và thiết kế thử nghiệm phù hợp vẫn cần thiết.

### 3.4. Actionable không đồng nghĩa với có quan hệ nhân quả

Một chỉ số có thể giúp nhóm hành động dù dữ liệu mới là quan sát. Chẳng hạn cohort từ một kênh có A7 thấp giúp nhóm đặt câu hỏi về chất lượng thu hút người dùng.

Nhưng không được kết luận rằng kênh đó gây ra A7 thấp khi các nhóm còn khác nhau về nhu cầu, quy mô hoặc thời điểm gia nhập. Khi cần biết thay đổi sản phẩm có tạo ra tác động hay không, nhóm phải dùng thiết kế kiểm chứng thích hợp, chẳng hạn thử nghiệm ngẫu nhiên khi khả thi.

## 4. Chỉ số bảo vệ: giới hạn đánh đổi được phép

Tối ưu một chỉ số luôn tạo ra sức ép hành vi. Nếu chỉ thưởng số lượt mời, nhóm có thể làm lời mời xuất hiện dày đặc. Nếu chỉ tối ưu hoàn tất thanh toán, nhóm có thể làm điều kiện mua khó nhận ra hơn. Chỉ số bảo vệ giúp phát hiện những đánh đổi trái với lợi ích người dùng hoặc mục tiêu kinh doanh.

### 4.1. Chọn theo rủi ro của thay đổi

| Thay đổi đang xem xét | Chỉ số mục tiêu có thể chọn | Rủi ro cần bảo vệ | Chỉ số bảo vệ có thể dùng |
|---|---|---|---|
| Nhắc người dùng thường xuyên hơn | Tỷ lệ hoàn thành tác vụ đúng hạn | Làm phiền, mất niềm tin | Tỷ lệ tắt nhắc, khiếu nại liên quan đến nhắc |
| Rút ngắn quy trình thanh toán | Tỷ lệ đơn được thanh toán | Mua nhầm hoặc hủy sau đó | Tỷ lệ hoàn tiền, liên hệ hỗ trợ do mua nhầm |
| Tăng nội dung đề xuất | Tỷ lệ phiên có nội dung hữu ích | Nội dung không phù hợp, chậm ứng dụng | Báo cáo nội dung có hại, độ trễ tải |
| Khuyến khích mời đồng đội | A7 | Lời mời không mong muốn | Tỷ lệ workspace phát sinh báo cáo lời mời không mong muốn |

Không cần biến mọi số liệu trong sản phẩm thành chỉ số bảo vệ của mọi thử nghiệm. Hãy ưu tiên các rủi ro có cơ chế phát sinh hợp lý từ thay đổi đang xét, rồi chọn tập nhỏ có người chịu trách nhiệm theo dõi.

### 4.2. Mỗi guardrail cần một quy tắc phản ứng

Một câu như “theo dõi chất lượng” quá mơ hồ. Thiết kế đầy đủ hơn gồm:

1. **Rủi ro:** điều gì có thể bị tổn hại?
2. **Phép đo:** cách phát hiện và phạm vi người bị ảnh hưởng.
3. **Giới hạn:** trần tuyệt đối, mức giảm tối đa hoặc biên suy giảm so với đối chứng.
4. **Nhịp kiểm tra:** khi nào dữ liệu đủ chín và ai xem cảnh báo?
5. **Hành động:** tạm dừng tăng phạm vi, quay lui, điều tra hay chờ thêm theo kế hoạch.

Ví dụ giả định:

```text
Rủi ro: workspace tạo ra lời mời không mong muốn.
Guardrail: % workspace đủ điều kiện có ít nhất một báo cáo xác thực
về lời mời không mong muốn trong 7 ngày từ lúc tạo workspace.

Mẫu số: toàn bộ workspace đủ điều kiện của nhánh được phân bổ,
kể cả workspace không gửi lời mời.

Giới hạn vận hành dùng trong ví dụ:
- Không vượt 1% tuyệt đối.
- Không tăng quá 0,5 điểm phần trăm so với đối chứng.

Khi vượt giới hạn quan sát:
Tạm dừng mở rộng, kiểm tra dữ liệu và điều tra trải nghiệm lời mời.
```

Mẫu số cố định theo workspace đủ điều kiện giúp quan sát tác hại trên toàn nhóm được phân bổ. Có thể đo thêm khiếu nại trên người nhận lời mời để hiểu chất lượng mỗi lần tiếp xúc, nhưng đó là một phép đo khác và cần định nghĩa riêng. Nếu số lời mời tăng, chỉ nhìn tỷ lệ trên lời mời có thể che mất tổng số người bị làm phiền.

Các ngưỡng trên chỉ là dữ liệu minh họa, không phải chuẩn áp dụng chung. Ngưỡng thực tế phụ thuộc mức rủi ro, nền hiện tại, khả năng phục hồi và cam kết của sản phẩm.

### 4.3. Phân biệt chặn vận hành và đánh giá thống kê

Quy tắc chặn vận hành có thể yêu cầu dừng mở rộng ngay khi xuất hiện sự cố nghiêm trọng hoặc khi số quan sát vượt trần. Nó bảo vệ người dùng trong lúc nhóm xác minh nguyên nhân.

Với các guardrail cần so sánh thống kê, nhóm nên chốt trước biên suy giảm có thể chấp nhận và cách đánh giá độ bất định. “Chưa thấy khác biệt có ý nghĩa thống kê” không chứng minh hai phương án an toàn tương đương. Mẫu nhỏ có thể chưa đủ sức phát hiện mức hại đáng kể.

Nếu khoảng bất định còn bao gồm mức suy giảm vượt biên đã chốt, kết luận phù hợp là **chưa chứng minh đạt guardrail**, không phải tự động cho qua. Không cần đợi có đủ bằng chứng thống kê mới xử lý một sự cố nghiêm trọng đã xác nhận.

### 4.4. Bảo vệ những người không xuất hiện trong chỉ số chính

Sản phẩm có thể tác động tới người nhận lời mời, người bán, tài xế, người kiểm duyệt hoặc nhân viên hỗ trợ, dù họ không nằm trong mẫu số chuyển đổi chính. Khi lập guardrail, hãy hỏi:

> Ai đang chịu chi phí để chỉ số chính của chúng ta tăng?

Một phép đo không thay thế được các yêu cầu bắt buộc về quyền riêng tư, an toàn hoặc khả năng tiếp cận. Không chấp nhận vi phạm đã biết chỉ vì chưa có dashboard ghi nhận.

## 5. Đặt chỉ số chính, chỉ số chẩn đoán và guardrail cạnh nhau

Một quyết định sản phẩm thường cần ba vai trò bổ sung:

- **Chỉ số chính:** cho biết giả thuyết về kết quả mong muốn có được ủng hộ hay không.
- **Chỉ số chẩn đoán:** giúp tìm bước nào thay đổi, ở đâu và với nhóm nào.
- **Chỉ số bảo vệ:** cho biết đánh đổi có nằm trong giới hạn cho phép không.

Với thử nghiệm cải tiến lời mời:

```text
Giả thuyết: lời mời có ngữ cảnh giúp nhóm bắt đầu cộng tác.

Chính: A7.

Chẩn đoán:
  Thấy lời mời → mở lời mời → tham gia → hoàn tất tác vụ.

Bảo vệ:
  Báo cáo lời mời không mong muốn.
  Lỗi gửi lời mời và độ trễ của luồng liên quan.

Theo dõi tiếp:
  Workspace còn cộng tác ở các tuần sau.
```

Chỉ số dẫn dắt và chỉ số kết quả dài hạn là một cách phân loại khác. A7 có thể là tín hiệu sớm, còn duy trì sử dụng là kết quả đến sau. Tín hiệu sớm cần được kiểm tra xem có thực sự liên quan tới giá trị lâu dài hay chỉ là một mốc dễ đạt.

Tổng lượt mở màn hình có thể vẫn được giữ như dữ liệu chẩn đoán. Vấn đề nằm ở việc dùng nó làm bằng chứng thành công thay cho kết quả mà giả thuyết đề cập.

## 6. Sản phẩm mẫu: tăng kích hoạt nhưng có nên triển khai rộng?

### 6.1. Bối cảnh và đề bài

Một sản phẩm quản lý công việc cho nhóm nhỏ đang thử lời mời gắn với tác vụ đầu tiên. Các số liệu dưới đây được tạo cho mục đích học tập.

- A là luồng hiện tại, B là luồng mới.
- Phân bổ ngẫu nhiên ở cấp workspace vì các thành viên cùng ảnh hưởng tới trải nghiệm cộng tác.
- Mỗi nhánh có 1.000 workspace mới đủ điều kiện, đều đã hoàn tất cửa sổ quan sát bảy ngày.
- Điều kiện đủ và loại trừ được chốt trước phân bổ. Phân tích theo nhánh được phân bổ, không chỉ lấy những workspace đã mở màn hình mời.
- Tất cả tỷ lệ theo workspace trong bảng dùng mẫu số 1.000 của nhánh tương ứng.
- Nhóm chọn A7 làm chỉ số chính. Guardrail lời mời áp dụng trần 1% và mức tăng tối đa 0,5 điểm phần trăm như phần trước.
- Guardrail hiệu năng là p95 thời gian phản hồi của cùng một thao tác mở luồng mời không vượt 1,5 giây trên cùng phạm vi thiết bị đã định nghĩa.

| Số liệu trong cửa sổ quan sát | A | B |
|---|---:|---:|
| Tổng lượt mở màn hình mời | 8.000 | 11.000 |
| Tổng lời mời đã gửi | 1.200 | 2.100 |
| Workspace đạt A7 | 240 | 300 |
| Workspace có ít nhất một báo cáo xác thực về lời mời không mong muốn | 5 | 20 |
| p95 thời gian phản hồi thao tác mở luồng mời | 1,2 giây | 1,3 giây |

Trước khi đọc lời giải, hãy trả lời:

1. Những con số nào dễ bị dùng làm vanity metrics trong báo cáo ra mắt?
2. Chỉ số chính thay đổi bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối?
3. Guardrail nào đang gặp vấn đề?
4. Có đủ cơ sở triển khai B cho toàn bộ người dùng không?
5. Bước điều tra tiếp theo nên tập trung vào đâu?

### 6.2. Tự đối chiếu

**Lượt mở màn hình và tổng lời mời chưa chứng minh cộng tác tốt hơn.** Lượt mở tăng 37,5%; lời mời tăng 75%. Chúng giúp hiểu cường độ tiếp xúc, nhưng có thể tăng chỉ vì giao diện thúc người dùng mở hoặc gửi nhiều lần hơn.

**A7 có tín hiệu cải thiện:**

```text
A7(A) = 240 / 1.000 = 24%
A7(B) = 300 / 1.000 = 30%

Chênh lệch tuyệt đối = 30% − 24% = +6 điểm phần trăm
Thay đổi tương đối   = (30% − 24%) / 24% = +25%
```

“Tăng 6%” dễ gây nhầm lẫn. Khi báo cáo, nêu rõ tăng 6 điểm phần trăm, tương đương tăng 25% tương đối so với A.

**Guardrail lời mời vượt giới hạn quan sát:**

```text
Tỷ lệ có báo cáo của A = 5 / 1.000 = 0,5%
Tỷ lệ có báo cáo của B = 20 / 1.000 = 2,0%

Chênh lệch = +1,5 điểm phần trăm.
```

B vượt cả trần tuyệt đối 1% và mức tăng tối đa 0,5 điểm phần trăm. Guardrail hiệu năng vẫn dưới trần quan sát: 1,3 giây nhỏ hơn 1,5 giây. Việc hiệu năng đạt yêu cầu không bù trừ cho rủi ro lời mời.

**Quyết định phù hợp là chưa triển khai rộng B.** Theo quy tắc vận hành đã chốt, nhóm tạm dừng mở rộng và điều tra guardrail. Nếu thiết kế ban đầu có quy tắc quay lui hoặc mức độ sự cố yêu cầu quay lui, thực hiện theo quy tắc đó.

Bảng số đếm cho phép tính các tỷ lệ và nhận diện việc vượt trần quan sát. Để tuyên bố tác động thử nghiệm đáng tin cậy, vẫn phải kiểm tra chất lượng phân bổ, độ bất định, điều kiện phân tích và kế hoạch kiểm định. Không suy ra kết luận thống kê chỉ từ việc một số lớn hơn số còn lại.

### 6.3. Điều tra để chọn giải pháp tiếp theo

Những câu hỏi có ích:

- Có sự kiện báo cáo bị ghi trùng hoặc gán sai workspace không?
- B có khuyến khích gửi lặp lại cho cùng người nhận không?
- Người dùng có hiểu rằng thao tác đó sẽ gửi lời mời thật không?
- Người nhận có biết ai mời, mời vào việc gì và cách từ chối không?
- Báo cáo tập trung ở bước nào hoặc phân khúc nào đã được xác định có liên quan?

Sau khi sửa nguyên nhân có bằng chứng, nhóm có thể thiết kế thử nghiệm mới với cùng mục tiêu và guardrail phù hợp. Không hợp thức hóa kết quả cũ bằng cách nâng trần khiếu nại sau khi thấy B vượt ngưỡng.

Đây cũng là thông tin để ưu tiên lộ trình: sửa cơ chế mời có thể có giá trị hơn bổ sung thêm kênh nhắc. Tuy nhiên, cần xác minh nguyên nhân trước khi cam kết giải pháp cụ thể. Một lần tăng A7 chưa đủ để tuyên bố sản phẩm đã có định vị đúng hoặc cải thiện khả năng giữ chân dài hạn.

### 6.4. Sản phẩm đầu ra: phiếu quyết định triển khai

Phiếu dưới đây là đầu ra hoàn chỉnh cho ca giả định trên, dùng để bàn giao giữa quản lý sản phẩm, phân tích dữ liệu và kỹ thuật. Các vai trò là phân công trong tình huống học tập, không phải mô tả một tổ chức có thật.

| Trường | Nội dung đã chốt cho ca này |
|---|---|
| Quyết định cần đưa ra | Có mở rộng B ra toàn bộ workspace mục tiêu không? |
| Giả thuyết | Lời mời gắn tác vụ giúp đồng đội tham gia và hoàn tất công việc thật trong bảy ngày. |
| Phạm vi đo | Phân bổ và phân tích theo workspace; 1.000 workspace đủ điều kiện mỗi nhánh, đủ bảy ngày; áp dụng hợp đồng A7 ở mục 3.2. |
| Kết quả chính | A7: A 24%, B 30%; chênh lệch +6 điểm phần trăm, tương đối +25%; chưa tự suy ra độ tin cậy thống kê. |
| Kết quả bảo vệ | Báo cáo lời mời: A 0,5%, B 2%; B vượt trần 1% và biên tăng 0,5 điểm phần trăm. p95 B 1,3 giây, dưới trần 1,5 giây. |
| Quyết định hiện tại | Không mở rộng B; kích hoạt quy tắc chặn vận hành về lời mời. Không bù vi phạm này bằng mức tăng A7. |
| Việc làm ngay và người chịu trách nhiệm | Quản lý sản phẩm dừng tăng phạm vi; phân tích dữ liệu kiểm tra gán nhánh, ghi trùng và độ trễ báo cáo; kỹ thuật kiểm tra gửi lặp, nội dung xác nhận và khả năng từ chối lời mời. |
| Điều kiện xem xét lại | Hoàn tất điều tra nguyên nhân và sửa lỗi đã xác minh; chốt trước kế hoạch kiểm chứng mới, guardrail, chất lượng dữ liệu và cách đánh giá độ bất định. Không nâng trần chỉ để hợp thức hóa B. |
| Theo dõi tiếp | Duy trì cộng tác các tuần sau; rủi ro đối với người nhận lời mời ngoài workspace; chi phí và mức phù hợp chiến lược trước quyết định mở rộng. |

**Ba lựa chọn thiết kế đáng chú ý:**

1. **Đơn vị workspace nhất quán:** các thành viên ảnh hưởng lẫn nhau nên phân bổ ở cấp workspace; giữ toàn bộ workspace đủ điều kiện trong phân tích tránh chỉ chọn nhóm đã tiếp xúc thành công.
2. **Mốc A7 cần hành vi cộng tác thật:** yêu cầu thành viên khác người tạo hoàn tất tác vụ không phải mẫu giúp chỉ số gần giá trị hơn số lượt mời. Vẫn cần kiểm tra chống thao túng và liên hệ với duy trì sử dụng.
3. **Tách lợi ích khỏi điều kiện bảo vệ:** A7 phục vụ giả thuyết, báo cáo lời mời bảo vệ người nhận, p95 bảo vệ chất lượng tương tác. Nhờ tách vai trò, nhóm biết chính xác vì sao chưa mở rộng và cần điều tra gì.

**Nhánh ngoại lệ để vận hành phiếu:**

| Điều kiện phát sinh | Cách xử lý |
|---|---|
| Một cohort mới chỉ được theo dõi năm ngày | Chưa đưa vào tỷ lệ A7 hoàn chỉnh; tách trạng thái đang chờ, dùng lại khi đủ bảy ngày theo cùng định nghĩa. Không coi chưa đạt là thất bại cuối cùng. |
| Hệ thống báo cáo lời mời ngừng ghi dữ liệu | Đánh dấu guardrail chưa đánh giá được và không mở rộng; xác minh dữ liệu nguồn, khôi phục và tính lại. Không ghi 0% vì không thấy sự kiện. |
| Không có workspace đủ điều kiện | Ghi tỷ lệ là không áp dụng, kèm mẫu số 0; không chia cho 0 hay thay bằng 0% để kết luận an toàn. |
| Báo cáo đến muộn nhưng liên quan lời mời trong cửa sổ đo | Áp dụng chính sách thời gian sự kiện và độ trễ đã chốt; cập nhật phiên bản báo cáo, đánh giá lại giới hạn và thông báo người phụ trách nếu kết luận thay đổi. |

## Lỗi thường gặp và cách sửa

### Lỗi 1. Đổi mẫu số sau khi biết kết quả

Chỉ tính người đã nhìn thấy biến thể có thể loại bỏ chính những người bị lỗi không tải được màn hình. Với thử nghiệm ở cấp workspace, kết quả chính thường cần giữ toàn bộ workspace đủ điều kiện theo nhánh phân bổ. Phân tích theo mức tiếp xúc có thể dùng bổ sung nếu nêu rõ giới hạn và phương pháp.

**Sai → Đúng:** “A7 trên workspace mở được màn hình mời” → “A7 trên toàn bộ workspace đủ điều kiện theo nhánh phân bổ”. Lưu phiên bản định nghĩa trước khi phân tích để không âm thầm đổi quần thể.

### Lỗi 2. So cohort chưa đủ thời gian

Người vừa đăng ký hôm qua chưa có đủ bảy ngày để đạt A7. Nếu so họ với cohort đã quan sát đủ, khác biệt có thể đến từ độ chín dữ liệu. Cần giữ cùng cửa sổ quan sát hoặc dùng phương pháp phù hợp cho dữ liệu chưa hoàn tất thời gian theo dõi.

**Sai → Đúng:** “Workspace đăng ký hôm qua chưa cộng tác nên A7 bằng 0” → “Cohort đang chờ đủ bảy ngày, chưa có A7 hoàn chỉnh”. Báo riêng lượng cohort đang chờ để người đọc biết phạm vi dữ liệu.

### Lỗi 3. Tối ưu hành vi dễ làm giả

Thưởng số tác vụ tạo mới có thể làm xuất hiện nhiều tác vụ mẫu hoặc rỗng. Thưởng lượt mời có thể tạo lời mời hàng loạt. Cần kiểm tra hành vi đại diện có còn phản ánh công việc thật mà người dùng muốn hoàn thành không.

**Nguyên nhân và cách sửa:** động lực đang thưởng hoạt động thay vì kết quả, khiến nhóm tối ưu sai giá trị. **Sai → Đúng:** “Tạo ba tác vụ mẫu là kích hoạt” → “Thành viên khác người tạo hoàn tất tác vụ thật theo hợp đồng A7”; kiểm tra mẫu dữ liệu để phát hiện lách quy tắc, không tùy tiện loại kết quả sau khi thấy số.

### Lỗi 4. Dùng nhiều chỉ số rồi chọn cái tăng

Nếu mỗi lần một chỉ số khác được gọi là “thành công”, nhóm không còn kiểm chứng cùng một giả thuyết. Hãy chốt chỉ số chính và vai trò của từng chỉ số trước khi xem kết quả. Các khám phá ngoài kế hoạch có thể tạo giả thuyết mới, cần gắn nhãn khám phá và xác minh tiếp.

**Sai → Đúng:** “A7 không tăng, nhưng lượt nhấp tăng nên ra mắt” → “Chưa xác nhận giả thuyết A7; lượt nhấp tạo câu hỏi điều tra mới”. Khi đánh giá nhiều chỉ số, áp dụng kế hoạch phân tích phù hợp để tránh chọn kết quả ngẫu nhiên thuận mắt.

### Lỗi 5. Chỉ nhìn tốc độ mà quên chất lượng

Thời gian xử lý giảm có thể do người dùng bỏ cuộc sớm hoặc hệ thống đóng yêu cầu chưa giải quyết. Hãy ghép tốc độ với kết quả hoàn tất đúng và rủi ro làm lại, thay vì khẳng định nhanh hơn luôn tốt hơn.

**Sai → Đúng:** “Thời gian xử lý trung bình giảm là thành công” → “Thời gian tới hoàn tất đúng giảm, trong khi tỷ lệ bỏ cuộc và yêu cầu làm lại đạt giới hạn đã chốt”. Định nghĩa rõ mốc bắt đầu, mốc kết thúc và cách theo dõi yêu cầu chưa hoàn tất để không loại mất trường hợp chậm.

### Lỗi 6. Coi không có sự kiện là không có vấn đề

Số lỗi bằng không có thể do SDK không gửi dữ liệu. Khi thay đổi hệ thống đo, cần kiểm tra dữ liệu mất, ghi trùng, sự kiện đến muộn, định danh và phiên bản lược đồ. Chỉ số bảo vệ im lặng trong lúc luồng thu thập hỏng không phải tín hiệu an toàn.

**Sai → Đúng:** “Không có sự kiện khiếu nại nên guardrail đạt” → “Nguồn đo lỗi, guardrail chưa đánh giá được; giữ phạm vi an toàn và đối chiếu nguồn xác thực trước khi kết luận”. Theo dõi sức khỏe nguồn đo tách biệt với số sự cố sản phẩm.

## 7. Quy trình chọn bộ chỉ số cho một quyết định

### Bước 1: Viết quyết định cần đưa ra

Ví dụ: “Có nên mở rộng luồng mời theo tác vụ cho nhóm người dùng mục tiêu hay cần sửa tiếp?” Câu hỏi này cụ thể hơn “đo hiệu quả tính năng”.

### Bước 2: Gắn giả thuyết với giá trị người dùng

Nêu rõ thay đổi được kỳ vọng giúp ai làm việc gì tốt hơn. Nếu nhóm chỉ nói “tăng tương tác”, hãy làm rõ tương tác đó có ích thế nào cho người dùng và định vị sản phẩm.

### Bước 3: Chọn một chỉ số chính dễ diễn giải

Ưu tiên phép đo gần với kết quả của giả thuyết và đủ nhạy trong thời gian ra quyết định. Nếu phải dùng tín hiệu sớm, ghi rõ giới hạn và kết quả dài hạn cần theo dõi tiếp.

### Bước 4: Chọn guardrail theo cơ chế rủi ro

Liệt kê ai có thể bị hại, chất lượng nào có thể giảm và chi phí nào có thể tăng. Mỗi guardrail cần định nghĩa, giới hạn, người phụ trách và hành động khi vi phạm.

### Bước 5: Chọn số liệu chẩn đoán vừa đủ

Chọn các bước hoặc phân khúc giúp tìm chỗ hỏng trong giả thuyết. Không dùng hàng chục phép đo phụ để thay thế việc chọn một kết quả chính rõ ràng.

### Bước 6: Chốt kế hoạch đo trước khi ra mắt

Thống nhất hợp đồng chỉ số, cửa sổ quan sát, cách so sánh, điều kiện dừng, mức độ bất định có thể chấp nhận và cách xử lý dữ liệu thiếu. Thời gian thử nghiệm và cỡ mẫu phải phù hợp với câu hỏi, không chọn chỉ vì “một tuần là đủ tiện”.

### Bước 7: Ra quyết định với cả lợi ích và đánh đổi

| Tình trạng bằng chứng | Hướng hành động |
|---|---|
| Chỉ số chính cải thiện đáng tin cậy và guardrail đạt điều kiện | Cân nhắc mở rộng từng bước, tiếp tục kiểm tra tác động dài hạn |
| Chỉ số chính cải thiện nhưng guardrail vi phạm | Không mở rộng theo kế hoạch cũ; bảo vệ người bị ảnh hưởng và điều tra |
| Chỉ số chính chưa rõ, guardrail chưa đủ bằng chứng đạt | Giữ phạm vi an toàn, bổ sung dữ liệu theo kế hoạch hoặc thiết kế lại |
| Không cải thiện chỉ số chính nhưng chỉ số phụ tăng | Không tuyên bố thành công theo giả thuyết ban đầu; dùng kết quả phụ để học tiếp |
| Dữ liệu đo hoặc phân bổ có lỗi | Xác minh và sửa phép đo trước khi diễn giải tác động |

Tăng chỉ số chính và đạt guardrail là điều kiện quan trọng, nhưng chưa tự động quyết định triển khai. Nhóm còn cần cân nhắc chi phí, tính phù hợp chiến lược, nguồn lực và giá trị cơ hội của các ưu tiên khác.

## Bài thực hành

Bốn bài độc lập dưới đây xếp từ nhận diện đến tính toán, xử lý ngoại lệ và thiết kế bộ chỉ số. Mọi số liệu và ngưỡng trong đề đều là giả định phục vụ học tập, không phải chuẩn vận hành chung.

### Bài 1. Phân loại theo cách sử dụng

Với bốn phát biểu sau, lập bảng bốn hàng gồm: vai trò hiện tại, giới hạn khi diễn giải và một thông tin cần bổ sung trước khi ra quyết định.

1. “Chúng ta đã có 500.000 tài khoản từ khi ra mắt.”
2. “Theo dõi số người mở email để tìm xem bước tiếp cận có thay đổi sau khi sửa tiêu đề không.”
3. “Chỉ mở rộng luồng mua mới nếu tỷ lệ hoàn tiền không suy giảm vượt biên đã chốt.”
4. “Dùng tỷ lệ hoàn tất công việc trong 24 giờ để quyết định có tiếp tục thử luồng rút gọn không.”

Không ép mọi dòng vào ba nhóm loại trừ nhau; cần nhận diện cả vai trò chẩn đoán nếu phù hợp.

### Bài 2. Tính lợi ích và kiểm tra đánh đổi

Một ứng dụng ghi chú thử luồng tạo ghi chú đầu tiên. Mỗi nhánh có 800 tài khoản mới đủ điều kiện, cùng hoàn tất bảy ngày quan sát. Chỉ số chính là tỷ lệ tài khoản tạo rồi tìm lại được ít nhất một ghi chú thật trong bảy ngày; mỗi tài khoản chỉ tính một lần. Bảng đã khử trùng lặp và không phát hiện lỗi phân bổ trong kiểm tra ban đầu.

| Đầu vào | A | B |
|---|---:|---:|
| Tài khoản đạt chỉ số chính | 160 | 200 |
| Tài khoản có ít nhất một khiếu nại xác thực về nhắc quá nhiều trong bảy ngày | 2 | 12 |
| p95 thao tác mở ghi chú trên cùng phạm vi thiết bị | 0,9 giây | 1,1 giây |

Guardrail khiếu nại có trần tuyệt đối 1% và mức tăng tối đa 0,4 điểm phần trăm so với A. Guardrail p95 có trần 1,2 giây. Quy tắc vận hành là không mở rộng nếu bất kỳ guardrail nào vượt giới hạn quan sát.

**Đầu ra:** tính tỷ lệ chính hai nhánh, chênh lệch tuyệt đối và tương đối; tính tỷ lệ khiếu nại và so từng giới hạn; viết quyết định ba câu gồm hành động, lý do và giới hạn của bằng chứng. Không cần tính kiểm định thống kê.

### Bài 3. Xử lý độ chín, ghi trùng và mẫu số bằng không

Nhóm cần tính A7 theo hợp đồng mục 3.2 cho cohort X tại thời điểm chốt dữ liệu. Các con số sau là số workspace, trừ dòng ghi rõ là sự kiện:

- Có 100 workspace được tạo, trong đó 80 đã đủ bảy ngày; 20 chưa đủ thời gian.
- Trong 80 workspace đủ bảy ngày có 10 workspace nội bộ phải loại theo quy tắc chốt trước; không có loại trừ nào khác.
- Trong các workspace vừa đủ điều kiện vừa đủ thời gian có 22 sự kiện hoàn tất hợp lệ, thuộc 18 workspace khác nhau; bốn sự kiện dư là gửi lại. Cả 18 workspace đều đáp ứng đầy đủ các điều kiện A7 khác.
- Cohort Y không có workspace nào đủ thời gian quan sát.
- Nguồn báo cáo lời mời của X bị gián đoạn nên chưa xác nhận được số workspace phát sinh khiếu nại, dù dashboard đang hiện 0.

**Đầu ra:** nêu tử số, mẫu số, A7 của X làm tròn hai chữ số thập phân; cách hiển thị A7 của Y; trạng thái guardrail của X; và hai thao tác kiểm tra dữ liệu cần làm trước khi cho phép mở rộng. Giải thích vì sao không được lấy 22 chia 100.

### Bài 4. Thiết kế hợp đồng chỉ số cho ứng dụng đặt lịch

Một ứng dụng đặt lịch báo cáo:

> “Tính năng tìm lịch trống thành công vì tổng lượt mở ứng dụng tăng 40%.”

Người dùng mục tiêu cần đặt được một cuộc hẹn phù hợp mà không phải trao đổi nhiều lần. Luồng mới gợi ý khung giờ và gửi thông báo cho các bên. Dữ liệu hiện có gồm mã yêu cầu, mã sự kiện để khử trùng lặp, thời điểm tạo yêu cầu, thời điểm từng bên xác nhận, thời điểm hủy kèm lý do và khiếu nại thông báo đã xác thực. Dùng UTC; yêu cầu nội bộ bị loại theo quy tắc chốt trước. Cần đánh giá xác nhận trong 24 giờ từ lúc tạo yêu cầu, và rủi ro trong bảy ngày từ lúc tạo. Chưa có dữ liệu nền hay biên suy giảm được phê duyệt.

**Đầu ra cần bàn giao:**

1. Một câu hỏi còn thiếu để kiểm chứng việc đặt lịch tốt hơn, thay vì chỉ nhìn lượt mở.
2. Hợp đồng chỉ số chính gồm quyết định, đơn vị phân tích, tử số, mẫu số, cửa sổ, loại trừ, khử trùng lặp và điểm so sánh.
3. Hai rủi ro và hai guardrail tương ứng, mỗi guardrail có công thức, cửa sổ, người phụ trách theo vai trò và hành động nếu vi phạm. Ghi rõ việc phải chốt ngưỡng trước thử nghiệm, không bịa một ngưỡng áp dụng chung.
4. Một chỉ số chẩn đoán giúp tìm bước cần sửa; nêu rõ sự kiện bổ sung nếu dữ liệu hiện có chưa đủ.
5. Ba quy tắc nghiệm thu dạng Given–When–Then, bao phủ trường hợp bình thường, mẫu số bằng không và dữ liệu bảo vệ bị thiếu.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Bài 1

| Phát biểu | Vai trò và giới hạn | Thông tin cần bổ sung |
|---|---|---|
| 1 | Số mô tả quy mô lịch sử, dễ thành vanity metric nếu dùng một mình để tuyên bố người dùng nhận thêm giá trị; tài khoản đã bỏ dùng vẫn nằm trong số tích lũy. | Cohort gần đây, hành vi giá trị và mức duy trì sử dụng, hoặc quyết định về quy mô mà số đếm hỗ trợ. |
| 2 | Chỉ số chẩn đoán bước tiếp cận; mở email không đồng nghĩa giải quyết được việc của người nhận. | Mẫu số email đủ điều kiện đã gửi thành công, cửa sổ, nhóm so sánh và giới hạn chính xác của phép ghi nhận lượt mở. |
| 3 | Tỷ lệ hoàn tiền là guardrail; cần đủ thời gian ghi nhận hoàn tiền, không chỉ nhìn chuyển đổi tức thời. | Tử số, mẫu số đơn đủ điều kiện, cửa sổ hoàn tiền, biên cụ thể và hành động khi vượt biên. |
| 4 | Có thể là actionable metric vì gắn với lựa chọn tiếp tục hay sửa luồng; chưa đủ để kết luận nhân quả. | Định nghĩa hoàn tất, nhóm đủ điều kiện, điểm so sánh, chất lượng phân bổ và quy tắc quyết định. |

Vai trò phụ thuộc cách dùng và quyết định đang xét, không chỉ phụ thuộc tên hoặc dạng số đếm/tỷ lệ.

### Bài 2

- Chỉ số chính: A = 160/800 = 20%; B = 200/800 = 25%. Chênh lệch = +5 điểm phần trăm; tương đối = 5/20 = +25%.
- Khiếu nại: A = 2/800 = 0,25%; B = 12/800 = 1,5%. B vượt trần 1%; mức tăng 1,25 điểm phần trăm cũng vượt biên 0,4 điểm phần trăm.
- p95 B = 1,1 giây, chưa vượt trần 1,2 giây. Kết quả này không bù được khiếu nại.

Quyết định mẫu: “Chưa mở rộng B và kiểm tra cơ chế nhắc cùng nguồn khiếu nại. Tỷ lệ chính tăng 5 điểm phần trăm nhưng guardrail khiếu nại vượt cả hai giới hạn đã chốt. Các tỷ lệ quan sát chưa thay thế việc đánh giá độ bất định và toàn bộ điều kiện phân tích thử nghiệm.”

### Bài 3

- X có mẫu số = 80 − 10 = 70 workspace; tử số = 18 workspace, không phải 22 sự kiện. A7(X) = 18/70 × 100% ≈ 25,71%.
- 20 workspace chưa đủ thời gian phải ở trạng thái đang chờ, không tự coi là thất bại. Mười workspace nội bộ bị loại đúng quy tắc ban đầu.
- A7(Y) là chưa có dữ liệu cohort đủ thời gian để tính, kèm mẫu số 0; không hiển thị 0%. Số 0% sẽ gợi rằng đã có cơ hội quan sát nhưng không workspace nào đạt.
- Guardrail X là chưa đánh giá được, không phải đạt. Dashboard 0 trong lúc nguồn đo hỏng không chứng minh không có khiếu nại.
- Hai kiểm tra cần làm: đối chiếu mã workspace và mã sự kiện để xác nhận khử trùng lặp/loại trừ đúng; khôi phục và đối soát nguồn khiếu nại, đánh giá độ đầy đủ và dữ liệu đến muộn rồi tính lại guardrail. Giữ phạm vi an toàn trong lúc chờ.

Lấy 22/100 trộn số sự kiện với số workspace, tính cả workspace nội bộ và chưa đủ thời gian, nên sai đồng thời đơn vị lẫn quần thể.

### Bài 4

**Câu hỏi:** người dùng có tạo được lịch phù hợp, được các bên xác nhận trong 24 giờ, với ít trao đổi hơn mà không tăng hủy sai giờ hoặc thông báo gây phiền không? Đồng thời kiểm tra nguồn tăng lượt mở; mở nhiều hơn có thể do phải tìm lại luồng.

**Hợp đồng chỉ số chính khả dĩ:**

| Thành phần | Định nghĩa đề xuất |
|---|---|
| Quyết định | Có nên mở rộng luồng gợi ý khung giờ không? |
| Đơn vị | Yêu cầu đặt lịch mới, định danh bằng mã yêu cầu. |
| Tử số | Số yêu cầu đủ điều kiện được tất cả các bên cần tham gia xác nhận trong [lúc tạo, lúc tạo + 24 giờ). |
| Mẫu số | Toàn bộ yêu cầu mới đủ điều kiện đã hoàn tất cửa sổ 24 giờ; giữ cả yêu cầu chưa xác nhận hoặc thất bại. |
| Cửa sổ và thời gian | 24 giờ tính từ thời điểm tạo yêu cầu theo UTC; tách cohort chưa đủ thời gian. |
| Loại trừ | Yêu cầu nội bộ theo quy tắc đã chốt trước phân bổ; không loại sau khi thấy kết quả. |
| Khử trùng lặp | Loại sự kiện gửi lại bằng mã sự kiện; mỗi mã yêu cầu chỉ đóng góp một lần vào tử số và mẫu số. |
| Điểm so sánh | Đối chứng đồng thời nếu thiết kế phân bổ phù hợp; chốt đơn vị phân bổ để xử lý việc các bên có thể dùng cả hai luồng. Chưa có thiết kế này thì không tự tuyên bố tác động nhân quả. |

**Hai guardrail:**

1. Chất lượng lịch: số yêu cầu đủ điều kiện có lịch xác nhận rồi bị hủy do sai giờ/xung đột trong bảy ngày từ lúc tạo, chia toàn bộ yêu cầu đủ điều kiện đã đủ bảy ngày. Phụ trách: quản lý sản phẩm và phân tích dữ liệu. Nếu vượt giới hạn được duyệt, dừng mở rộng và kiểm tra múi giờ/cách xác nhận. Có thể đo bổ sung tỷ lệ hủy trên lịch đã xác nhận để chẩn đoán, nhưng không lẫn hai mẫu số.
2. Trải nghiệm thông báo: số yêu cầu đủ điều kiện có ít nhất một khiếu nại xác thực về thông báo trong bảy ngày, chia toàn bộ yêu cầu đủ điều kiện đã đủ bảy ngày; giữ cả yêu cầu không tạo thông báo. Phụ trách: vận hành trải nghiệm và kỹ thuật thông báo. Khi vượt giới hạn, giữ phạm vi an toàn, điều tra gửi lặp và cơ chế từ chối nhận.

Cả hai cần ngưỡng, nhịp kiểm tra và hành động cụ thể được phê duyệt trước thử nghiệm dựa trên dữ liệu nền/rủi ro. Chưa có các đầu vào đó thì hợp đồng chưa sẵn sàng để kết luận mở rộng. Cũng không mở rộng chỉ vì chỉ số chính đã đủ 24 giờ trong khi guardrail bảy ngày còn chưa chín.

**Chẩn đoán:** tỷ lệ yêu cầu đi từ xem khung giờ đến chọn được một khung giờ, theo mã yêu cầu và cửa sổ 24 giờ. Phải bổ sung sự kiện xem/chọn khung giờ vì dữ liệu đề cho chưa có. Chỉ số này giúp định vị bước bị kẹt chứ không thay thế lịch được xác nhận.

**Ba quy tắc nghiệm thu:**

- **Given** một yêu cầu đủ điều kiện, đã đủ 24 giờ và mọi bên xác nhận trong cửa sổ, **When** hệ thống nhận thêm một sự kiện gửi lại cùng mã, **Then** yêu cầu vẫn chỉ tăng tử số và mẫu số một lần. Quy tắc bảo vệ đơn vị đo khỏi ghi trùng.
- **Given** một cohort có 0 yêu cầu đủ điều kiện đã đủ 24 giờ, **When** tạo báo cáo, **Then** hiển thị chưa có tỷ lệ, kèm mẫu số 0 và trạng thái chờ; không ghi 0% hay kết luận thất bại.
- **Given** nguồn khiếu nại bị gián đoạn, **When** xét mở rộng, **Then** đánh dấu guardrail chưa đánh giá được, không mở rộng và giao người phụ trách đối soát. Thiếu bằng chứng không đồng nghĩa an toàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên gắn nhãn mọi số đếm là vanity metric và mọi tỷ lệ là actionable metric?
2. Một chỉ số giúp tìm chỗ cần sửa có tự chứng minh thay đổi sản phẩm là nguyên nhân không? Vì sao?
3. Chỉ số chính, chỉ số chẩn đoán và guardrail trả lời ba loại câu hỏi nào?
4. Điều gì xảy ra nếu nhóm coi “không khác biệt có ý nghĩa thống kê” là bằng chứng guardrail không suy giảm?
5. Vì sao chia khiếu nại cho tổng lời mời có thể che rủi ro khi số lời mời tăng mạnh?
6. Khi người nhận lời mời không nằm trong mẫu số A7, nhóm có thể bỏ qua tác động tới họ không? Nêu lý do.

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Vai trò phụ thuộc quyết định và bối cảnh. Tổng đơn hoàn tất có thể giúp quyết định năng lực vận hành; tỷ lệ chuyển đổi bị đổi mẫu số có thể gây hiểu lầm. Cần xét định nghĩa, điểm so sánh và hành động, không chỉ dạng biểu diễn.
2. Không. Dữ liệu quan sát có thể bị ảnh hưởng bởi nguồn người dùng, thời điểm hoặc thành phần nhóm. Nó hướng điều tra; kết luận nhân quả cần thiết kế kiểm chứng và điều kiện phân tích phù hợp.
3. Chỉ số chính hỏi giả thuyết về kết quả mong muốn có được ủng hộ không; chỉ số chẩn đoán hỏi thay đổi ở bước hoặc nhóm nào; guardrail hỏi đánh đổi có nằm trong giới hạn không. Ba vai trò hỗ trợ nhau, không được lấy chỉ số phụ tăng để thay mục tiêu đã chốt.
4. Nhóm có thể cho qua mức hại mà mẫu nhỏ chưa đủ khả năng phát hiện. Cần đánh giá độ bất định so với biên suy giảm đã chốt; nếu vẫn bao gồm mức hại vượt biên thì chưa chứng minh đạt. Sự cố nghiêm trọng đã xác nhận vẫn phải xử lý ngay.
5. Mẫu số lời mời có thể tăng nhanh hơn số người bị làm phiền, làm tỷ lệ trên từng lời mời giảm trong khi tổng tác hại tăng. Nên nhìn thêm phạm vi người nhận/workspace bị ảnh hưởng và số lượng tuyệt đối, với định nghĩa riêng, để không che quy mô tác động.
6. Không. Họ vẫn chịu chi phí của thay đổi dù không đóng góp vào A7. Guardrail phải bao phủ cơ chế tác hại có lý do, và quyền riêng tư, an toàn hay khả năng tiếp cận không thể bị bỏ qua chỉ vì dashboard không đo họ.

</details>

## Checklist nghiệm thu

- [ ] Nêu được quyết định sản phẩm và giả thuyết về giá trị người dùng trước khi chọn chỉ số.
- [ ] Gán vai trò chính, chẩn đoán hoặc bảo vệ cho từng chỉ số; không dùng số tăng thuận mắt để đổi mục tiêu sau thử nghiệm.
- [ ] Hợp đồng chỉ số ghi đủ đơn vị, tử số, mẫu số, điều kiện đủ và loại trừ đã chốt trước.
- [ ] Cửa sổ, mốc bắt đầu, múi giờ và trạng thái cohort chưa đủ thời gian được hiển thị rõ.
- [ ] Kiểm thử khử trùng lặp, định danh, dữ liệu mất/đến muộn và mẫu số 0; không biến dữ liệu thiếu thành 0%.
- [ ] Chốt điểm so sánh, đơn vị phân bổ và kế hoạch phân tích phù hợp; không suy nhân quả chỉ từ so sánh trước–sau.
- [ ] Báo thay đổi tỷ lệ bằng điểm phần trăm và phần trăm tương đối với mẫu số so sánh rõ ràng.
- [ ] Mỗi guardrail có công thức, cửa sổ, giới hạn, người phụ trách, nhịp kiểm tra và hành động khi vi phạm.
- [ ] Xem xét người chịu tác động ngoài mẫu số chính và phân khúc rủi ro có cơ sở; không chỉ nhìn trung bình chung.
- [ ] Tách chặn vận hành khỏi kết luận thống kê; không coi chưa có ý nghĩa thống kê là chứng minh an toàn.
- [ ] Phiếu quyết định ghi rõ lợi ích, giới hạn bằng chứng, guardrail vi phạm hoặc chưa đánh giá được và điều kiện xem xét lại.
- [ ] Trước mở rộng, kiểm tra cả độ chín guardrail, chất lượng dữ liệu, chi phí và kế hoạch theo dõi kết quả dài hạn.

## Tóm tắt để sử dụng trong công việc

- Đừng hỏi chỉ số có “đẹp” không; hãy hỏi nó giúp kiểm chứng điều gì và thay đổi quyết định nào.
- Vanity metrics thường thiếu bối cảnh hoặc bị dùng để thay thế bằng chứng về giá trị. Cùng một số liệu có thể hữu ích trong bối cảnh khác.
- Actionable metrics cần định nghĩa đo lường rõ, điểm so sánh phù hợp và hành động dự kiến. Có khả năng dẫn tới hành động không đồng nghĩa đã chứng minh quan hệ nhân quả.
- Guardrails xác định giới hạn đánh đổi, gồm cả tác động tới người không nằm trong chỉ số chính. Phải chốt cách phản ứng trước khi xem kết quả.
- Không mở rộng chỉ vì chỉ số chính tăng nếu guardrail vi phạm, dữ liệu hỏng hoặc bằng chứng vẫn quá bất định.

Một bộ chỉ số tốt giúp nhóm nói rõ: **giá trị nào đang tăng, ai có thể đang chịu chi phí, và vì sao bước tiếp theo là hợp lý**.

## Tài liệu tham khảo

1. [Google Research — Measuring the User Experience on a Large Scale: User-Centered Metrics for Web Applications](https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/)
   Tra cứu HEART và quy trình nối mục tiêu sản phẩm với phép đo lấy người dùng làm trung tâm.
2. [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/)
   Tra cứu vai trò của OEC, chỉ số chẩn đoán, chất lượng dữ liệu và guardrail; cách phát hiện suy giảm ngoài dự kiến.
3. [Microsoft Research — STEDII Properties of a Good Metric](https://www.microsoft.com/en-us/research/articles/stedii-properties-of-a-good-metric/)
   Tra cứu thuộc tính chỉ số dễ diễn giải, có thể hành động, đáng tin cậy và không che khuất nhóm bị ảnh hưởng.
