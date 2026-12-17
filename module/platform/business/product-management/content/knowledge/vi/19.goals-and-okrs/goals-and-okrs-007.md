# Chọn chỉ số dẫn dắt, chỉ số kết quả và chỉ số bảo vệ

> **Trọng tâm bài học:** Chọn đồng thời chỉ số phản ánh kết quả đích, tín hiệu sớm về cơ chế tạo giá trị và ranh giới không được đánh đổi. **Nguyên tắc cốt lõi:** Tín hiệu dẫn dắt tăng chưa chứng minh mục tiêu đã đạt; chỉ quyết định mở rộng khi phép đo đáng tin, kết quả đủ chín và các điều kiện bảo vệ được đáp ứng.

## Mục tiêu học tập

- Phân biệt vai trò kết quả, dẫn dắt và bảo vệ theo một mục tiêu và khoảng thời gian cụ thể.
- Thiết kế hợp đồng chỉ số có tử số, mẫu số, đơn vị phân tích, cửa sổ quan sát và quy tắc dữ liệu rõ ràng.
- Tính tỷ lệ, chênh lệch điểm phần trăm và thay đổi tương đối mà không đánh đồng ba đại lượng.
- Phát hiện thiên lệch do loại người không thành công, lứa chưa đủ tuổi và suy luận nhân quả từ tương quan.
- Đưa ra quyết định tiếp tục, sửa hoặc dừng khi tín hiệu sớm, kết quả và bảo vệ mâu thuẫn nhau.

## 1. Ba vai trò, không phải ba loại con số cố định

Một nhóm sản phẩm có thể tăng số lượt đăng ký nhưng không làm người dùng nhận được nhiều giá trị hơn. Một thay đổi khác làm doanh thu tăng trong tháng này nhưng khiến khách hàng khó hủy dịch vụ, mất niềm tin và rời đi sau đó. Vì vậy, chọn một con số để tối ưu chưa đủ: cần biết con số đó đại diện cho kết quả nào, hành vi nào có thể tạo ra kết quả và điều gì không được đánh đổi.

Trong quản lý sản phẩm, ba vai trò chỉ số giúp nối việc xác định vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng và điều chỉnh lộ trình:

- **Chỉ số kết quả** cho biết giá trị mong muốn đã xuất hiện hay chưa.
- **Chỉ số dẫn dắt** cung cấp tín hiệu sớm về cơ chế có thể tạo ra giá trị đó.
- **Chỉ số bảo vệ** giúp phát hiện tác hại hoặc chi phí không chấp nhận được khi theo đuổi mục tiêu.

Bài học này hướng đến việc chọn được một bộ chỉ số đủ gọn để ra quyết định, thay vì chỉ xây một bảng theo dõi nhiều số liệu. Sau khi học, bạn có thể phân loại chỉ số theo mục tiêu cụ thể, viết định nghĩa đo lường rõ ràng, đọc các tín hiệu mâu thuẫn và quyết định nên tiếp tục, sửa hay dừng một sáng kiến.

### Chỉ số kết quả: điều người dùng hoặc doanh nghiệp thực sự cần thay đổi

Chỉ số kết quả, thường được gọi là *lagging indicator*, phản ánh kết quả sau khi một chuỗi hành vi hoặc tác động đã diễn ra. Nó thường gần với mục tiêu hơn nhưng có độ trễ, và có thể chịu ảnh hưởng bởi nhiều yếu tố ngoài một tính năng.

Ví dụ:

| Mục tiêu sản phẩm | Chỉ số kết quả có thể phù hợp | Vì sao cần chờ |
|---|---|---|
| Giúp nhóm làm việc duy trì cộng tác | Tỷ lệ nhóm mới vẫn cộng tác ở tuần thứ 5 | Nhóm phải có cơ hội sử dụng qua nhiều tuần |
| Giúp người mua nhận hàng đúng hẹn | Tỷ lệ đơn giao không muộn hơn thời điểm đã cam kết | Chỉ xác định sau khi đơn đến hạn |
| Giúp người học vận dụng kiến thức | Tỷ lệ người học giải đúng một bài vận dụng sau khóa học | Cần hoàn tất giai đoạn học và đánh giá |
| Tăng giá trị kinh doanh từ khách hàng hiện hữu | Doanh thu giữ lại từ một tập khách hàng cố định trong kỳ | Cần quan sát gia hạn, giảm gói hoặc rời bỏ |

Doanh thu không tự động là chỉ số kết quả tốt nhất cho mọi mục tiêu. Với một vấn đề về cộng tác, mức độ người dùng tiếp tục cộng tác có thể phản ánh thành công trực tiếp hơn doanh thu quý, vốn còn phụ thuộc giá bán, hợp đồng và kênh thu hút khách hàng. Tuy nhiên, duy trì sử dụng cũng chỉ là một đại diện cho giá trị, không phải bằng chứng đầy đủ rằng mọi nhu cầu của người dùng đã được đáp ứng.

Một chỉ số kết quả hữu ích cần trả lời: **nếu con số này thay đổi đúng hướng, chúng ta có lý do tin rằng mục tiêu đã tiến triển không?**

### Chỉ số dẫn dắt: tín hiệu sớm về một cơ chế có thể tác động

Chỉ số dẫn dắt, thường gọi là *leading indicator*, theo dõi hành vi hoặc trạng thái xuất hiện trước kết quả đích và có quan hệ hợp lý với kết quả ấy.

Ví dụ, với mục tiêu tăng duy trì cộng tác ở tuần 5, nhóm có thể theo dõi tỷ lệ nhóm mới trải nghiệm được một lần cộng tác thực sự trong 7 ngày đầu. Tín hiệu này đến sớm hơn việc chờ đến tuần 5 và có thể được tác động qua quy trình làm quen sản phẩm.

Một chỉ số không trở thành dẫn dắt chỉ vì được cập nhật nhanh. Số lượt mở ứng dụng có thể có sớm nhưng chỉ phản ánh việc thông báo đang gây gián đoạn. Số lượt bấm nút mời thành viên không chứng minh rằng người được mời đã tham gia hay cùng làm việc.

Một ứng viên chỉ số dẫn dắt mạnh có ba đặc điểm:

1. **Đến đủ sớm** để nhóm còn điều chỉnh trong chu kỳ ra quyết định.
2. **Có cơ chế giải thích được** từ hành vi đến giá trị, không chỉ có biểu đồ cùng tăng.
3. **Có thể tác động một cách lành mạnh** bằng sản phẩm, thay vì chỉ tăng nhờ ép buộc, thay cách ghi nhận hoặc thay tập người dùng.

Cần phân biệt **chỉ số dự báo** và **đòn bẩy nhân quả**. Những người dùng vốn có nhu cầu cao có thể vừa hoàn tất thiết lập sớm vừa duy trì lâu. Việc ép mọi người hoàn tất thêm bước thiết lập chưa chắc làm họ duy trì tốt hơn. Tương quan giúp chọn ứng viên để kiểm chứng; nó chưa chứng minh một can thiệp sẽ tạo ra kết quả.

### Chỉ số bảo vệ: ranh giới của một cải thiện chấp nhận được

Chỉ số bảo vệ, hay *guardrail metric*, theo dõi điều không được xấu đi quá mức khi tối ưu mục tiêu chính. Nó biến câu “tăng trưởng nhưng không làm hại trải nghiệm” thành một giới hạn có thể hành động.

Ví dụ:

- Tăng tỷ lệ hoàn tất thanh toán nhưng không làm tăng lỗi thu tiền.
- Tăng tương tác với nội dung nhưng không làm tăng nội dung bị báo cáo là gây hại.
- Tăng cộng tác nhóm nhưng không gây lỗi lưu công việc hoặc gửi lời mời trái mong muốn.
- Giảm thời gian xử lý hỗ trợ nhưng không làm giảm chất lượng giải quyết vấn đề.

Bảo vệ không có nghĩa chỉ theo dõi “cho biết”. Mỗi chỉ số bảo vệ cần có ngưỡng hoặc quy tắc phản ứng. Một số giới hạn cho phép biến động nhỏ; một số sự cố như truy cập dữ liệu trái phép cần xử lý ngay khi xác nhận, không đợi đủ cỡ mẫu để kiểm định thống kê.

### Vai trò phụ thuộc vào mục tiêu và khoảng thời gian

Không có danh sách cố định rằng “duy trì luôn là kết quả, tương tác luôn là dẫn dắt”. Duy trì tuần 5 có thể là kết quả của sáng kiến làm quen sản phẩm, đồng thời là tín hiệu dẫn dắt cho khả năng gia hạn năm sau. Doanh thu có thể là kết quả chính của chiến lược kinh doanh, nhưng lại là chỉ số bảo vệ trong một thử nghiệm giảm quảng cáo để cải thiện trải nghiệm.

Cách phân loại đúng là hoàn thành câu:

> Với mục tiêu **X**, trong khoảng thời gian **Y**, chỉ số **Z** đóng vai trò **kết quả / dẫn dắt / bảo vệ** vì **lý do cụ thể này**.

Một chỉ số có thể giữ nhiều vai trò ở các cấp quản lý khác nhau. Trong một thử nghiệm cụ thể, nên nói rõ vai trò chính để tránh mỗi người đọc cùng một con số theo một cách.

## 2. Bắt đầu từ chuỗi giá trị, không bắt đầu từ dữ liệu sẵn có

Giả sử một sản phẩm quản lý công việc dành cho nhóm gặp vấn đề: nhiều nhóm đăng ký nhưng chỉ một người sử dụng, sau đó bỏ sản phẩm. Nhóm sản phẩm đề xuất một luồng làm quen giúp người tạo nhóm mời đồng đội và cùng hoàn tất công việc đầu tiên.

Chuỗi giả thuyết và các ranh giới có thể biểu diễn như sau:

```mermaid
flowchart TD
    A["Vấn đề: nhóm mới chưa trải nghiệm giá trị cộng tác"] --> B["Can thiệp: tạo công việc thật và xác nhận mời đồng đội"]
    B --> C["Dẫn dắt: hai thành viên cùng làm trong 7 ngày"]
    C -.-> D["Giá trị kỳ vọng: phối hợp dễ hơn và có lý do quay lại"]
    D -.-> E["Kết quả: duy trì cộng tác ở tuần 5"]
    B --> F["Bảo vệ: lỗi lưu và cấp quyền truy cập"]
    F --> G{"Có vi phạm ranh giới?"}
    G -->|Có| H["Dừng mở rộng và xử lý tác hại"]
    G -->|Không| I["Đối chiếu kết quả đủ chín và độ bất định"]
    E --> I
```

Mũi tên nét đứt là quan hệ giả thuyết cần kiểm chứng, không phải bằng chứng nhân quả. Ranh giới gồm không làm mất hoặc không lưu được cập nhật, không tự ý mời người khác và không mở rộng quyền xem dữ liệu; chúng được kiểm tra trong suốt quá trình, không chờ đến tuần 5.

Chuỗi này giúp phân biệt ba thứ thường bị đánh đồng:

| Thành phần | Ví dụ | Có đủ để chứng minh thành công không? |
|---|---|---|
| Đầu ra công việc của đội sản phẩm | Phát hành luồng làm quen mới | Không; mới chứng minh đã giao một giải pháp |
| Hành vi sớm | Nhóm có hai người cùng tham gia một công việc | Chưa; là tín hiệu của cơ chế cần kiểm chứng |
| Kết quả đích | Nhóm tiếp tục cộng tác ở tuần 5 | Gần mục tiêu hơn, nhưng vẫn cần so sánh và kiểm tra tác hại |

Khi chọn chỉ số, hãy thử hỏi “vì sao?” ngược từ kết quả. Vì sao muốn người dùng hoàn tất thiết lập? Vì điều đó giúp họ làm gì? Vì sao hành vi ấy có giá trị? Nếu không trả lời được, chỉ số có thể đang đo sự thuận tiện của đội sản phẩm thay vì nhu cầu của người dùng.

Ngược lại, cũng cần hỏi “bằng cách nào?” xuôi từ một tính năng đến kết quả. Nếu một thay đổi không có cơ chế hợp lý để tác động chỉ số, gắn nó với một OKR lớn không làm giả thuyết trở nên đáng tin hơn.

## 3. Quy trình chọn bộ chỉ số đủ gọn để dùng

### Bước 1: Ghi rõ quyết định mà bộ chỉ số phải hỗ trợ

Ví dụ: “Sau thử nghiệm, có nên mở rộng luồng làm quen mới cho các nhóm tự đăng ký hay không?” Quyết định này khác với “Tháng này đội làm việc có năng suất không?” nên cũng cần bộ chỉ số khác.

Viết kèm:

- Đối tượng: nhóm mới tự đăng ký, không phải toàn bộ tài khoản hiện có.
- Vấn đề: chưa trải nghiệm được cộng tác, không phải chưa biết mọi tính năng.
- Kỳ quan sát: 7 ngày cho tín hiệu sớm, 35 ngày để biết kết quả tuần 5.
- Phạm vi can thiệp: luồng làm quen, không bao gồm thay giá hoặc đổi chính sách bán hàng.

Phạm vi rõ giúp không gán một biến động chung của doanh nghiệp cho một thay đổi nhỏ trong sản phẩm.

### Bước 2: Chọn một kết quả chính gần với giá trị nhất có thể

Ưu tiên chỉ số đủ trực tiếp với mục tiêu, có định nghĩa ổn định và có thể quan sát trong thời gian phù hợp. Với ví dụ trên, chọn tỷ lệ nhóm mới duy trì cộng tác ở tuần 5 thay vì tổng số bình luận toàn hệ thống.

Tổng bình luận có thể tăng vì thu hút thêm nhóm mới, vì công việc trở nên khó hiểu hoặc vì một nhóm lớn phát sinh tranh luận dài. Nó không trả lời rõ liệu nhóm mới có hình thành thói quen cộng tác hay không.

“Gần với giá trị” không có nghĩa phải đo hoàn hảo mọi giá trị. Nếu chỉ số là đại diện, hãy ghi rõ giới hạn và bổ sung nghiên cứu định tính phù hợp. Không nên đổi sang chỉ số dễ tăng chỉ vì kết quả thật mất nhiều thời gian hơn để đo.

### Bước 3: Chọn rất ít tín hiệu dẫn dắt có thể kiểm chứng

Với mỗi ứng viên, kiểm tra:

| Câu hỏi | Dấu hiệu tốt | Dấu hiệu cần nghi ngờ |
|---|---|---|
| Có đến trước kết quả không? | Hành vi trong 7 ngày đầu, trước tuần 5 | Cùng đo lại hành vi ở tuần 5 dưới tên khác |
| Có cơ chế giá trị không? | Hai người cùng xử lý công việc thật | Chỉ có lượt xem màn hình hướng dẫn |
| Có đủ gần can thiệp không? | Luồng mới trực tiếp tháo gỡ bước cộng tác đầu tiên | Chỉ số phụ thuộc chủ yếu vào mùa tuyển dụng |
| Có khó bị “làm đẹp” không? | Hành động do thành viên thực hiện, loại trừ tác vụ tự sinh | Công việc mẫu tự hoàn tất vẫn được tính |
| Có đo được nhất quán không? | Sự kiện và định danh nhóm rõ | Thay thiết bị làm người dùng bị tính thêm lần |

Một đến ba chỉ số dẫn dắt thường dễ giữ trọng tâm hơn một danh sách dài. Đây là lựa chọn thiết kế, không phải hạn mức bắt buộc. Nếu cần nhiều chỉ số chẩn đoán, vẫn có thể theo dõi riêng nhưng không coi tất cả là tiêu chí thành công ngang nhau.

### Bước 4: Tìm đánh đổi có khả năng xảy ra nhất

Hỏi: “Nếu đội chỉ được thưởng khi chỉ số chính tăng, họ có thể vô tình làm điều gì gây hại?”

Ví dụ, nếu chỉ được tối ưu số nhóm mời đồng đội, đội có thể gửi quá nhiều thông báo hoặc làm việc mời trở thành bắt buộc. Nếu chỉ tối ưu tốc độ hoàn tất, đội có thể bỏ bước xác nhận quyền truy cập quan trọng.

Từ đó chọn chỉ số bảo vệ theo rủi ro thực tế:

- Độ tin cậy: tỷ lệ lưu công việc thất bại.
- Trải nghiệm: tỷ lệ người nhận đánh dấu lời mời là không mong muốn.
- Chi phí: chi phí phục vụ mỗi nhóm có cộng tác, nếu can thiệp làm tăng đáng kể tài nguyên sử dụng.
- Quyền riêng tư và quyền truy cập: số sự cố được xác nhận do luồng mới cấp sai quyền.

Không nhất thiết biến mọi rủi ro thành một tỷ lệ. Một quy tắc không cho phép hành vi tự động gửi lời mời nếu chưa được xác nhận cũng là điều kiện thiết kế cần giữ. Số liệu sau phát hành không thay thế trách nhiệm phòng ngừa.

### Bước 5: Kiểm tra khả năng đo trước khi chốt mục tiêu

Một chỉ số đúng về ý nghĩa vẫn có thể không dùng được nếu dữ liệu thiếu. Cần xác nhận có thể:

- Xác định đúng đơn vị người dùng, nhóm, đơn hàng hoặc giao dịch.
- Ghi nhận thời điểm đủ tin cậy và phân biệt dữ liệu đến muộn.
- Tính cả các đối tượng không phát sinh sự kiện thành công vào mẫu số.
- Loại trừ tài khoản thử nghiệm, bot và dữ liệu mẫu theo quy tắc xác định trước.
- Giữ cùng định nghĩa giữa phiên bản cũ và mới.
- Phân biệt đối tượng đủ tuổi quan sát với đối tượng chưa đến hạn.

Nếu chưa đáp ứng, công việc ưu tiên có thể là hoàn thiện đo lường, không phải đặt mục tiêu tăng trưởng dựa trên con số đang thiếu.

### Bước 6: Chốt cách ra quyết định trước khi nhìn kết quả

Ghi trước chỉ số kết quả chính, các tín hiệu sớm, chỉ số bảo vệ, mức thay đổi có ý nghĩa và những trường hợp cần tạm dừng. Mức thay đổi có ý nghĩa cần dựa vào giá trị người dùng, chi phí triển khai, nền hiện tại và độ bất định của phép đo, không phải chọn sau khi thấy nhóm nào thắng.

Nếu thử nhiều chỉ số rồi chỉ báo cáo chỉ số tăng đẹp nhất, đội dễ chọn một dao động ngẫu nhiên. Thay đổi giả thuyết trong quá trình học là bình thường, nhưng phải đánh dấu đó là phân tích khám phá và kiểm chứng lại, thay vì sửa tiêu chí chiến thắng cho một thử nghiệm đã chạy.

## 4. Viết “hợp đồng chỉ số” để cả đội tính cùng một con số

Tên như “tỷ lệ kích hoạt” hoặc “tỷ lệ giữ chân” chưa phải định nghĩa đo lường. Một hợp đồng chỉ số ngắn nên có các trường sau:

| Trường | Nội dung cần chốt |
|---|---|
| Vai trò và mục đích | Kết quả, dẫn dắt hay bảo vệ; quyết định nào dùng chỉ số này |
| Đơn vị phân tích | Một người, một nhóm, một đơn hàng hay một lần thao tác |
| Tập đủ điều kiện | Ai được đưa vào; loại trừ theo quy tắc nào |
| Tử số | Điều kiện chính xác để được tính là đạt |
| Mẫu số | Toàn bộ đối tượng có cơ hội đạt trong cùng phạm vi |
| Thời gian | Điểm bắt đầu, cửa sổ quan sát, múi giờ và độ trễ dữ liệu |
| Nguồn và quy tắc dữ liệu | Sự kiện, định danh, khử trùng lặp, xử lý dữ liệu đến muộn |
| Mốc so sánh | Nhóm đối chứng, mức nền hoặc kỳ trước có thể so sánh |
| Diễn giải và hành động | Hướng tốt, ngưỡng cảnh báo, người chịu trách nhiệm xử lý |
| Giới hạn | Thiên lệch, phần giá trị chưa phản ánh, phân đoạn cần kiểm tra |

### Ví dụ định nghĩa đủ chính xác

Trong một tình huống học tập, quy ước **ngày 0** là thời điểm máy chủ ghi nhận nhóm mới được tạo. “7 ngày đầu” là khoảng từ thời điểm đó đến trước khi đủ 7 × 24 giờ; “tuần 5” là khoảng từ khi đủ 28 × 24 giờ đến trước khi đủ 35 × 24 giờ. Cửa sổ này tương ứng ngày 29–35 nếu đếm ngày tạo nhóm là ngày thứ nhất.

**Chỉ số dẫn dắt: tỷ lệ nhóm cộng tác sớm**

```text
Tử số:
Số nhóm đủ điều kiện có ít nhất hai thành viên người thật khác nhau
thực hiện hành động có ý nghĩa trên cùng một công việc do người dùng tạo,
trong 7 ngày đầu kể từ lúc tạo nhóm.

Hành động có ý nghĩa:
Cập nhật trạng thái, hoàn tất công việc hoặc gửi bình luận trên công việc.
Không tính chỉ xem trang, lời mời chưa được chấp nhận, bot hoặc sự kiện tự sinh.

Mẫu số:
Toàn bộ nhóm đủ điều kiện trong lứa đăng ký đã hoàn tất 7 ngày quan sát,
bao gồm nhóm không có hoạt động sau đăng ký.

Tỷ lệ cộng tác sớm = Tử số / Mẫu số × 100%.
```

Việc yêu cầu “cùng một công việc” là một giả thuyết về trải nghiệm cộng tác thật trong sản phẩm này, không phải chuẩn bắt buộc cho mọi công cụ quản lý công việc. Nếu quy trình người dùng thường chia việc độc lập, nhóm phải nghiên cứu và chọn một định nghĩa phản ánh đúng cách cộng tác của họ.

**Chỉ số kết quả: tỷ lệ nhóm duy trì cộng tác ở tuần 5**

```text
Tử số:
Số nhóm đủ điều kiện có ít nhất hai thành viên người thật khác nhau
thực hiện hành động có ý nghĩa trong tuần 5.
Ở chỉ số này không yêu cầu hai người thao tác trên cùng một công việc.

Mẫu số:
Toàn bộ nhóm đủ điều kiện trong lứa đăng ký đã hoàn tất 35 ngày quan sát,
không chỉ những nhóm từng cộng tác sớm.

Tỷ lệ duy trì tuần 5 = Tử số / Mẫu số × 100%.
```

Nếu chỉ đưa các nhóm đã cộng tác sớm vào mẫu số của chỉ số kết quả chính, bạn đã đổi câu hỏi thành “trong số nhóm vượt qua một mốc sớm, bao nhiêu nhóm duy trì?”. Câu hỏi đó có thể hữu ích để chẩn đoán, nhưng không thay thế kết quả trên toàn bộ tập được thử nghiệm. Thành phần nhóm vượt mốc có thể bị chính can thiệp làm thay đổi.

**Chỉ số bảo vệ: tỷ lệ thao tác lưu công việc thất bại**

```text
Tử số:
Số yêu cầu lưu logic kết thúc bằng lỗi khiến cập nhật không được lưu.

Mẫu số:
Tổng số yêu cầu lưu logic trong 7 ngày đầu của các nhóm trong thử nghiệm.

Mỗi ý định lưu có một submission_id; các lần tự động thử lại của cùng ý định
không được tính thành nhiều yêu cầu. Một yêu cầu chỉ được tính thành công
khi hệ thống xác nhận lưu bền vững theo quy tắc đã công bố của sản phẩm.
```

Định nghĩa lỗi không nên chỉ đếm những sự kiện mà máy khách gửi thành công. Nếu hệ thống giám sát bị mất dữ liệu khi ứng dụng lỗi, tỷ lệ lỗi có thể giảm đúng lúc sản phẩm tệ đi. Cần đối soát nguồn dữ liệu phù hợp và có tín hiệu về tính đầy đủ của phép đo.

## 5. Ví dụ hoàn chỉnh: chỉ số sớm tăng nhưng chưa nên mở rộng

### Bối cảnh và giả thuyết

Một sản phẩm quản lý công việc có nhiều nhóm mới dùng một mình rồi bỏ. Đội xây luồng làm quen B để gợi ý một công việc thật, giúp người tạo nhóm chọn đồng đội và xác nhận lời mời rõ ràng. Luồng A là phiên bản hiện tại.

Giả thuyết:

> Nếu nhóm mới trải nghiệm cộng tác thật trong 7 ngày đầu dễ hơn, nhiều nhóm sẽ tiếp tục cộng tác ở tuần 5, mà không tăng lỗi lưu công việc hoặc gây sự cố cấp quyền.

Tất cả số liệu và ngưỡng dưới đây là **giả định để học**, không phải chuẩn ngành hay bằng chứng về một sản phẩm thật.

Thiết kế đo:

- Chỉ gồm các nhóm mới tự đăng ký, không phải nhóm thử nghiệm nội bộ hay bot; quy tắc đủ điều kiện được chốt trước khi phân nhóm.
- Phân ngẫu nhiên ở cấp nhóm để thành viên cùng một nhóm thấy cùng một luồng. Cần kiểm tra thêm nguy cơ một người thuộc nhiều nhóm làm ảnh hưởng chéo giữa các nhánh.
- Giữ nguyên nhánh đã phân khi phân tích, kể cả nhóm không hoàn tất làm quen.
- Kết quả bên dưới chỉ gồm cùng một lứa đã đủ 35 ngày ở cả hai nhánh. Các chỉ số 7 ngày được tính lại trên chính lứa này để bảng so sánh dễ kiểm tra.
- Dữ liệu lỗi lưu đo trong 7 ngày đầu; kết quả duy trì đo trong tuần 5.

Bộ chỉ số đã thống nhất:

| Vai trò | Chỉ số | Cách dùng |
|---|---|---|
| Kết quả chính | Tỷ lệ nhóm duy trì cộng tác ở tuần 5 | Muốn tăng đủ để tạo giá trị; đánh giá cả độ bất định |
| Dẫn dắt | Tỷ lệ nhóm cộng tác sớm trong 7 ngày | Kiểm tra cơ chế; không thay thế kết quả chính |
| Bảo vệ độ tin cậy | Tỷ lệ thao tác lưu thất bại trong 7 ngày đầu | Không vượt 1,0% và không tăng quá 0,2 điểm phần trăm so với A |
| Bảo vệ quyền truy cập | Sự cố cấp sai quyền do luồng mới đã được xác nhận | Một sự cố được xác nhận là điều kiện tạm dừng và xử lý |

Hai giới hạn của lỗi lưu là điều kiện phải giữ đồng thời. Một mức lỗi dưới trần tuyệt đối vẫn có thể không được chấp nhận nếu xấu đi quá nhiều so với trải nghiệm đang có.

### Dữ liệu quan sát

| Đại lượng | Luồng A | Luồng B |
|---|---:|---:|
| Nhóm đủ điều kiện, đã hoàn tất 35 ngày quan sát | 1.000 | 1.000 |
| Nhóm cộng tác sớm trong 7 ngày đầu | 420 | 500 |
| Nhóm duy trì cộng tác ở tuần 5 | 320 | 330 |
| Yêu cầu lưu logic trong 7 ngày đầu | 20.000 | 20.000 |
| Yêu cầu lưu logic thất bại | 120 | 240 |
| Sự cố cấp sai quyền được xác nhận do luồng mới | 0 | 0 |

Tính toán:

```text
Cộng tác sớm:
A = 420 / 1.000 = 42%
B = 500 / 1.000 = 50%
Chênh lệch tuyệt đối = 50% − 42% = +8 điểm phần trăm
Thay đổi tương đối = (50% − 42%) / 42% ≈ +19,0%

Duy trì tuần 5:
A = 320 / 1.000 = 32%
B = 330 / 1.000 = 33%
Chênh lệch tuyệt đối = +1 điểm phần trăm
Thay đổi tương đối = (33% − 32%) / 32% ≈ +3,1%

Lưu thất bại:
A = 120 / 20.000 = 0,6%
B = 240 / 20.000 = 1,2%
Chênh lệch tuyệt đối = +0,6 điểm phần trăm
```

Không viết “cộng tác sớm tăng 8%” nếu ý định là tăng từ 42% lên 50%. Tăng **8 điểm phần trăm** và tăng **19,0% tương đối** là hai cách mô tả khác nhau của cùng một thay đổi. Nên ghi rõ loại thay đổi trong báo cáo và OKR.

### Diễn giải theo từng vai trò

**Tín hiệu sớm tích cực:** B có tỷ lệ cộng tác sớm cao hơn A. Điều này phù hợp với phần đầu của giả thuyết, nhưng chưa đủ để nói B làm nhóm duy trì lâu hơn.

**Kết quả đích còn chưa rõ:** tỷ lệ duy trì quan sát tăng 1 điểm phần trăm. Bảng điểm ước lượng này chưa đủ để khẳng định một cải thiện đáng tin cậy hay đáng giá về kinh doanh. Cần đánh giá độ bất định, cỡ mẫu và mức thay đổi tối thiểu có ý nghĩa đã định trước. Việc dữ liệu đã đủ 35 ngày giải quyết vấn đề độ chín của lứa, không tự giải quyết vấn đề độ chính xác thống kê.

**Bảo vệ bị vi phạm:** lỗi lưu của B đạt 1,2%, vừa vượt trần 1,0%, vừa tăng 0,6 điểm phần trăm so với A, cao hơn giới hạn 0,2 điểm. Không được dùng mức tăng cộng tác sớm để bù trừ cho lỗi lưu trong một “điểm tổng hợp” rồi tuyên bố thắng.

**Không quan sát sự cố quyền truy cập không có nghĩa là đã chứng minh an toàn tuyệt đối.** Dữ liệu này chỉ nói chưa có sự cố được xác nhận trong phạm vi quan sát. Các kiểm tra quyền truy cập và cơ chế báo cáo vẫn phải hoạt động.

### Quyết định sản phẩm

Theo quy tắc bảo vệ của tình huống, chưa mở rộng B. Tạm dừng mở rộng, và theo kế hoạch phản ứng đã duyệt, tắt hoặc thu hẹp phần can thiệp gây lỗi trong lúc xác minh và sửa lỗi lưu. Không tiếp tục duy trì một trải nghiệm có hại chỉ để thu thêm mẫu cho chỉ số chính.

Sau khi sửa, cần xác nhận phép đo, kiểm tra độ tin cậy và kiểm chứng lại phiên bản đã thay đổi. Không gộp tùy tiện dữ liệu trước và sau khi sửa như thể chúng là cùng một can thiệp. Nếu tiếp tục đánh giá tác động, phải ghi rõ phiên bản và kế hoạch phân tích phù hợp.

Điều học được cho lộ trình không phải “luồng làm quen vô ích”, cũng không phải “luồng mới thắng”. Kết luận đúng hơn là: giải pháp đang tạo thêm hành vi sớm theo định nghĩa hiện tại, nhưng gây vấn đề độ tin cậy và chưa có đủ bằng chứng về cải thiện duy trì. Ưu tiên tiếp theo là tháo gỡ tác hại và kiểm tra xem hành vi sớm có thực sự đại diện cho giá trị lâu dài hay không.

### Sản phẩm đầu ra: phiếu quyết định và bảng quy tắc

Phiếu dưới đây là đầu ra hoàn chỉnh cho lần đọc dữ liệu giả định này. Các quy tắc phải được thống nhất trước khi xem kết quả; bảng ghi nhận cách áp dụng chúng, không đặt lại ngưỡng sau khi biết B có lỗi.

| Trường | Nội dung đã chốt cho tình huống |
|---|---|
| Quyết định cần đưa ra | Có mở rộng B cho nhóm mới tự đăng ký không? |
| Phạm vi và phiên bản | Luồng A hiện tại so với luồng B trước sửa lỗi; phân nhóm ở cấp nhóm, giữ nguyên nhánh khi phân tích |
| Định nghĩa đo | Dùng các hợp đồng tại phần 4; ngày 0 là thời điểm tạo nhóm trên máy chủ, cửa sổ tính theo thời lượng và mốc thời gian UTC |
| Nguồn đối soát | Danh sách nhóm đủ điều kiện và nhánh được phân; nhật ký hành động của thành viên; kết quả lưu bền vững theo `submission_id`; sổ sự cố quyền truy cập đã xác minh |
| Lứa báo cáo | Chỉ lứa đã đủ 35 ngày; chỉ số sớm và lỗi lưu lấy 7 ngày đầu của chính lứa này; không loại nhóm bỏ làm quen |
| Người chịu trách nhiệm | Nhà phân tích xác nhận tập nhóm và phép đo; phụ trách kỹ thuật xử lý lỗi lưu; phụ trách an toàn dữ liệu xử lý cấp quyền; PM ghi quyết định phạm vi triển khai |
| Kết luận lần đọc | Không mở rộng B: lỗi lưu 1,2% vượt trần 1,0% và tăng 0,6 điểm phần trăm, vượt giới hạn tăng 0,2 điểm; duy trì chỉ tăng quan sát 1 điểm |
| Việc tiếp theo | Thu hẹp hoặc tắt phần can thiệp gây lỗi theo kế hoạch đã duyệt; kỹ thuật sửa và đối soát; nhà phân tích tách phiên bản sau sửa; PM chỉ xem xét lại sau kiểm tra bảo vệ và kế hoạch kiểm chứng mới |

Áp dụng bảng từ trên xuống; dòng đầu tiên phù hợp quyết định hành động tức thời:

| Ưu tiên | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| 1 | Có người đang dùng B | Xác nhận một sự cố cấp sai quyền do B | Dừng phần can thiệp liên quan và kích hoạt xử lý sự cố; không chờ kiểm định hiệu quả |
| 2 | Có số liệu lỗi lưu đã đối soát | Lỗi B vượt 1,0% **hoặc** tăng hơn 0,2 điểm phần trăm so với A | Không mở rộng; xử lý nguyên nhân, dù chỉ số dẫn dắt tăng |
| 3 | Chưa có vi phạm đã xác nhận | Thiếu dữ liệu để xác minh bảo vệ hoặc còn sự cố nghi ngờ | Không kết luận an toàn; giữ phạm vi kiểm soát hoặc tạm dừng theo kế hoạch rủi ro, xác minh trước |
| 4 | Bảo vệ trong giới hạn và dữ liệu đáng tin | Lứa chưa đủ 35 ngày hoặc bằng chứng hiệu quả chưa đủ | Tiếp tục theo kế hoạch quan sát đã chốt, không gọi tín hiệu sớm là thành công |
| 5 | Các kiểm tra bảo vệ và dữ liệu đều đạt | Lứa đủ tuổi, bằng chứng hiệu quả đáp ứng tiêu chí phân tích và mức cải thiện có ý nghĩa đã định trước | Xem xét mở rộng có kiểm soát, tiếp tục giám sát ở quy mô lớn |

**Ba lựa chọn thiết kế cần giữ:**

1. **Phân nhóm ở cấp nhóm và giữ cả nhóm không hoàn tất:** tránh trộn hai trải nghiệm trong cùng nhóm và tránh làm đẹp mẫu số bằng cách chỉ chọn người thành công. Người thuộc nhiều nhóm vẫn là nguy cơ ảnh hưởng chéo cần kiểm tra riêng.
2. **Tách cửa sổ 7 ngày và tuần 5:** cho phép phát hiện cơ chế và tác hại sớm nhưng không đánh tráo tín hiệu sớm thành duy trì dài hơn. Dùng cùng lứa đủ tuổi trong bảng kết quả giúp kiểm tra phép tính, không phải lý do để trì hoãn giám sát lỗi trực tiếp.
3. **Bảo vệ có quyền chặn quyết định:** hai giới hạn lỗi lưu phải cùng đạt, còn một sự cố cấp quyền được xác nhận kích hoạt xử lý ngay. Cách này tránh bù trừ tác hại bằng một điểm tổng hợp tăng trưởng.

**Nhánh biên:** Nếu một nhóm mới tạo được 10 ngày, nhóm ấy đủ cửa sổ dẫn dắt nhưng chưa được đưa vào mẫu số duy trì tuần 5; ghi “chưa đến hạn”, không ghi “không duy trì”. Nếu mất nhật ký lưu ở B, không gán số lỗi thiếu thành 0: đánh dấu bảo vệ “chưa xác minh”, đối soát dữ liệu và áp dụng dòng 3. Nếu đồng thời đã xác nhận sự cố quyền truy cập thì dòng 1 vẫn được ưu tiên, không lấy việc thiếu dữ liệu làm lý do chờ.

## 6. Dùng bộ chỉ số trong OKR, thử nghiệm và điều hành sản phẩm

### Kết nối OKR với giả thuyết, không biến kế hoạch giao việc thành kết quả

Một cách mô tả phù hợp cho tình huống học tập:

- **Mục tiêu:** giúp nhóm mới hình thành cách cộng tác bền vững bằng sản phẩm.
- **Kết quả then chốt:** tăng tỷ lệ nhóm tự đăng ký duy trì cộng tác ở tuần 5 từ mức nền đã xác nhận đến mức đích được thống nhất, trong kỳ mục tiêu xác định.
- **Giả thuyết sáng kiến:** luồng làm quen mới có thể tăng cộng tác sớm và từ đó cải thiện duy trì.
- **Ranh giới:** không vượt giới hạn lỗi lưu và không gây cấp sai quyền.

Khi đưa vào OKR thực tế, phải điền mốc nền, mức đích, ngày bắt đầu, ngày kết thúc và ngày chốt dữ liệu đủ chín. Không tự đặt một con số trông tham vọng mà chưa xem dữ liệu, khả năng tác động và thời gian quan sát.

“Phát hành luồng làm quen” là mốc triển khai, không phải kết quả người dùng. Chỉ số dẫn dắt có thể là kết quả then chốt trung gian khi phù hợp, nhưng cần nói rõ đây là đại diện đang được kiểm chứng, không giả vờ nó đã thay thế được kết quả đích.

### Nhịp theo dõi nên phù hợp với tốc độ xuất hiện tín hiệu

| Khi nào | Điều cần xem | Quyết định có thể hỗ trợ |
|---|---|---|
| Trước khi phát hành | Sự kiện đúng, mẫu số đúng, cách chia nhánh, kiểm tra quyền truy cập | Đã sẵn sàng đo và phát hành có kiểm soát chưa? |
| Trong giai đoạn đầu | Lỗi, tác hại, tính đầy đủ dữ liệu | Có cần dừng ngay hoặc sửa đo lường không? |
| Khi lứa đủ 7 ngày | Cộng tác sớm và các bước rơi rụng | Cơ chế dự kiến có xuất hiện không? |
| Khi lứa đủ 35 ngày | Duy trì tuần 5, độ bất định, phân đoạn quan trọng | Có bằng chứng cho kết quả đích không? |
| Sau mở rộng | Kết quả và tác hại ở quy mô lớn, các lứa mới | Tác động có bền và có còn đúng khi quy mô đổi không? |

Độ trễ báo cáo khác với độ trễ kết quả. Một chỉ số có thể được cập nhật trên bảng theo dõi mỗi phút nhưng vẫn phải chờ 35 ngày mới đủ tuổi quan sát. Không so lứa mới chỉ có 10 ngày sử dụng với lứa cũ đã đủ 35 ngày rồi kết luận duy trì giảm.

Nếu cần kết thúc kỳ kế hoạch trước khi lứa cuối đủ tuổi, hãy công bố rõ tập lứa đã chín và lịch cập nhật phần còn lại. Không điền đối tượng chưa đến hạn thành “không duy trì”.

### Chuẩn bị phản ứng cho các tổ hợp tín hiệu

| Dẫn dắt | Kết quả | Bảo vệ | Cách đọc hợp lý |
|---|---|---|---|
| Tăng | Chưa đủ tuổi quan sát | Trong giới hạn | Có tín hiệu sớm; tiếp tục theo kế hoạch, chưa tuyên bố đạt mục tiêu |
| Tăng | Không cải thiện với bằng chứng đủ mạnh | Trong giới hạn | Kiểm tra chỉ số đại diện hoặc giả thuyết chuyển từ hành vi sang giá trị |
| Không tăng | Tăng | Trong giới hạn | Có thể tồn tại cơ chế khác hoặc chỉ số dẫn dắt bị chọn sai |
| Tăng | Tăng | Vượt giới hạn | Xử lý tác hại; không tự động mở rộng chỉ vì chỉ số chính tốt |
| Giảm | Giảm | Trong giới hạn | Xem lại can thiệp và phép đo; không giữ giải pháp chỉ vì đã đầu tư nhiều |

Trong mọi trường hợp, kiểm tra chất lượng dữ liệu trước khi giải thích một câu chuyện sản phẩm. Dữ liệu sự kiện bị thiếu không phải bằng chứng rằng hành vi đã biến mất.

Đối với thử nghiệm ngẫu nhiên, việc xem liên tục rồi dừng ngay khi có kết quả đẹp có thể làm sai độ tin cậy của kết luận nếu kế hoạch phân tích không cho phép cách làm đó. Thiết kế thời điểm đọc và phương pháp phân tích phù hợp trước khi chạy. Ngược lại, ngưỡng an toàn nghiêm trọng cần cơ chế dừng riêng, không phụ thuộc vào thời điểm kiểm định hiệu quả.

## Lỗi thường gặp và cách sửa

### Chọn thứ có sẵn thay vì thứ đại diện cho giá trị

**Biểu hiện:** Đổi tên số lượt xem màn hình thành “thành công của người dùng” vì dễ lấy dữ liệu. **Nguyên nhân và hệ quả:** Đo thuận tiện thay vì đo giá trị khiến đội có thể tăng lượt xem mà trải nghiệm không tốt lên. **Cách sửa:** Ghi rõ khoảng trống đo lường và bổ sung sự kiện cho tác vụ thành công; chẳng hạn đổi “lượt xem trang mời” thành “nhóm có hai người cùng xử lý công việc thật”, rồi kiểm chứng liên hệ với kết quả đích.

### Làm đẹp tỷ lệ bằng cách thu hẹp mẫu số

**Biểu hiện:** Báo tỷ lệ duy trì chỉ trên nhóm đã hoàn tất thiết lập, bỏ các nhóm rời đi giữa luồng mới. **Nguyên nhân và hệ quả:** Điều kiện chọn mẫu chịu ảnh hưởng của can thiệp nên kết quả có thể trông tốt dù trải nghiệm tổng thể tệ hơn. **Cách sửa:** Chốt tập đủ điều kiện trước can thiệp và giải thích mọi loại trừ; phân tích trên tập đã được phân nhóm để tránh tự chọn người thành công sau can thiệp.

### Nhầm tỷ lệ với tổng lượng

**Biểu hiện:** Chỉ trình bày phần trăm rồi kết luận số người bị ảnh hưởng đã giảm. **Nguyên nhân và hệ quả:** Quy mô mẫu thay đổi có thể khiến tỷ lệ lỗi giảm trong khi tổng số người bị ảnh hưởng tăng; tỷ lệ duy trì tăng trong khi số nhóm duy trì giảm do đầu vào giảm. **Cách sửa:** Khi quyết định phụ thuộc cả hai, hiển thị tỷ lệ cùng tử số và mẫu số, không chỉ một con số phần trăm.

### Dùng trung bình để che khuất phân đoạn bị hại

**Biểu hiện:** Dùng mức cải thiện trung bình để bỏ qua phản ánh từ nhóm nhỏ. **Nguyên nhân và hệ quả:** Thay đổi có thể chỉ giúp nhóm lớn trong khi làm nhóm nhỏ giảm khả năng lưu công việc. **Cách sửa:** Chọn trước một số phân đoạn quan trọng như quy mô nhóm hoặc nền tảng; khi diễn giải cần xét số lượng quan sát và nguy cơ chênh lệch ngẫu nhiên vì kiểm tra quá nhiều lát cắt. Phân đoạn khám phá là cơ sở đặt giả thuyết tiếp, không tự động là kết luận chắc chắn.

### Biến chỉ số dẫn dắt thành đích duy nhất

**Biểu hiện:** Thưởng chỉ theo số lời mời hoặc số công việc hoàn tất. **Nguyên nhân và hệ quả:** Tối ưu đại diện tách khỏi giá trị có thể khuyến khích spam hoặc tạo công việc mẫu quá dễ. **Cách sửa:** Định nghĩa hành động có giá trị, loại tác vụ tự sinh, theo dõi kết quả thật và đặt bảo vệ cho lời mời không mong muốn.

### Gán quan hệ nhân quả từ quan sát đơn thuần

**Biểu hiện:** Thấy “người dùng tính năng” duy trì cao hơn rồi khẳng định tính năng gây ra cải thiện. **Nguyên nhân và hệ quả:** Hai nhóm có thể khác động lực, kinh nghiệm và nhu cầu; so trước–sau chiến dịch thu hút khách hàng cũng có thể nhầm thay đổi thành phần người dùng với tác động sản phẩm. **Cách sửa:** Kiểm chứng bằng thử nghiệm ngẫu nhiên phù hợp khi khả thi; nếu không, nêu rõ yếu tố gây nhiễu và giới hạn chắc chắn, không viết rằng đã chứng minh tác động chỉ từ tương quan.

### Đặt ngưỡng bảo vệ sau khi thấy kết quả

**Biểu hiện:** Lỗi tăng rồi đội mới nâng ngưỡng để tiếp tục triển khai. **Nguyên nhân và hệ quả:** Chọn điều kiện theo kết quả đã thấy làm chỉ số bảo vệ mất tác dụng. **Cách sửa:** Chốt ngưỡng và phản ứng trước khi chạy; nếu hiểu biết mới tạo lý do chính đáng để thay đổi, ghi quyết định minh bạch của người chịu trách nhiệm rủi ro, lý do và phạm vi áp dụng. Không âm thầm viết lại tiêu chí cho kết quả đã có.

### Coi không có dữ liệu là không có tác hại

**Biểu hiện:** Báo lỗi bằng 0 khi giám sát gián đoạn hoặc không ai gửi phản ánh. **Nguyên nhân và hệ quả:** Có thể chưa đủ người sử dụng, kênh báo lỗi khó tiếp cận hoặc sự kiện không được ghi nhận; số 0 tạo cảm giác an toàn sai. **Cách sửa:** Hiển thị độ phủ dữ liệu, thời điểm cập nhật và các khoảng gián đoạn; đánh dấu “chưa xác minh” nếu thiếu dữ liệu. Đối chiếu số định lượng với phản hồi hỗ trợ và quan sát người dùng khi cần, không dùng để phủ nhận vấn đề đã được xác nhận.

## Bài thực hành

### Bài tập 1: Sửa bộ chỉ số cho một sáng kiến

Một ứng dụng học ngoại ngữ có mục tiêu giúp người mới thực sự vận dụng được mẫu câu đã học. Đội đề xuất:

1. Kết quả chính: số lượt mở ứng dụng mỗi ngày.
2. Dẫn dắt: số màn hình hướng dẫn đã phát hành.
3. Bảo vệ: “không ảnh hưởng trải nghiệm”.

Hãy thay ba đề xuất bằng các chỉ số rõ hơn. Với mỗi chỉ số, nêu đơn vị phân tích, cửa sổ đo và một điểm có thể làm sai lệch. Không cần tự đặt ngưỡng số khi chưa có dữ liệu nền.

### Bài tập 2: Phân biệt hành vi sớm và kết quả

Một nhóm quan sát thấy người hoàn tất hồ sơ trong ngày đầu có tỷ lệ gia hạn cao hơn người chưa hoàn tất. Đội muốn bắt buộc điền thêm năm trường hồ sơ vì cho rằng điều này chắc chắn làm gia hạn tăng.

Hãy trả lời:

- Dữ kiện hiện có chứng minh được điều gì và chưa chứng minh được điều gì?
- Cần kiểm chứng giả thuyết nào trước khi triển khai rộng?
- Chọn một chỉ số kết quả, một chỉ số dẫn dắt và hai chỉ số bảo vệ phù hợp.

### Bài tập 3: Tính toán và quyết định

Trong một thử nghiệm giả định độc lập với ví dụ ở phần 5, tất cả nhóm đều đã đủ thời gian quan sát:

| Đại lượng | A | B |
|---|---:|---:|
| Nhóm đủ điều kiện | 800 | 800 |
| Nhóm cộng tác sớm | 320 | 400 |
| Nhóm duy trì tuần 5 | 240 | 248 |
| Yêu cầu lưu logic | 10.000 | 12.000 |
| Yêu cầu lưu thất bại | 50 | 120 |

Quy tắc bảo vệ đã chốt: tỷ lệ lỗi lưu không được vượt 0,8%, đồng thời không được tăng quá 0,2 điểm phần trăm so với A.

1. Tính ba tỷ lệ của từng nhánh.
2. Tính chênh lệch tuyệt đối của ba chỉ số.
3. Có nên mở rộng B chỉ vì cộng tác sớm tăng không?
4. Tại sao chưa thể khẳng định cải thiện duy trì là chắc chắn chỉ từ bảng này?

### Bài tập 4: Thiết kế hợp đồng và xử lý dữ liệu chưa đủ

Một sản phẩm đặt lớp thể thao thử luồng gợi ý lớp kèm tùy chọn mời bạn cho người mới, với mục tiêu giúp họ **thực sự tham dự ít nhất một buổi trong 28 ngày đầu**. Quy tắc đủ điều kiện được chốt khi đăng ký, loại tài khoản nội bộ và bot. Dữ liệu giả định độc lập:

| Lứa | Người đủ điều kiện | Tuổi quan sát của toàn bộ lứa | Người đặt ít nhất một lớp trong 7 ngày đầu | Người thực sự tham dự trong 28 ngày đầu |
|---|---:|---|---:|---|
| L | 600 | Đã đủ 28 ngày | 300 | 150, đã đối soát đủ |
| M | 200 | Mới đủ 10 ngày | 100 | Chưa đến hạn |

Trước thí điểm, đội chốt chỉ số bảo vệ là số sự cố luồng mới tự gửi lời mời khi chưa có xác nhận của người dùng; một sự cố đã được xác minh sẽ kích hoạt tạm dừng. Hiện chưa có sự cố được xác nhận nhưng nhật ký xác nhận chỉ phủ 60% lượt gửi. Không có nhóm đối chứng trong đợt này.

Yêu cầu đầu ra:

1. Viết ba dòng hợp đồng cho kết quả, dẫn dắt và bảo vệ: đơn vị phân tích, tử số, mẫu số nếu là tỷ lệ, cửa sổ và nguồn đối soát.
2. Tính tỷ lệ đặt lớp sớm trên các lứa đủ tuổi và tỷ lệ tham dự trên các lứa đủ tuổi; nêu rõ lứa nào được tính ở mỗi phép đo.
3. Viết ba quy tắc cho: thiếu nhật ký xác nhận, xác nhận có gửi tự động trái quy tắc, và phép đo đầy đủ nhưng chưa có bằng chứng tác động. Gán người xử lý và quyết định có mở rộng ngay không.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài tập 1

Một bộ chỉ số có thể dùng:

| Vai trò | Định nghĩa, đơn vị phân tích và cửa sổ | Một sai lệch cần kiểm soát |
|---|---|---|
| Kết quả | Tỷ lệ người mới đạt tiêu chí bài vận dụng vào cuối tuần 4; tử số là người đạt, mẫu số là toàn bộ người mới đủ điều kiện đã đủ 28 ngày, đơn vị là người | Chỉ tính người quay lại làm bài hoặc hạ độ khó đề có thể làm số tăng mà năng lực không tăng |
| Dẫn dắt | Tỷ lệ người mới hoàn tất ít nhất một bài luyện có phản hồi sửa lỗi trong 3 ngày đầu; mẫu số là người đủ điều kiện đã đủ 72 giờ, đơn vị là người | Bài luyện quá dễ hoặc tự hoàn tất không phản ánh học thật |
| Bảo vệ | Tỷ lệ phiên học có lỗi mất tiến độ trong 7 ngày đầu; mẫu số là toàn bộ phiên học trong cửa sổ đó, đơn vị là phiên, khử trùng lặp theo mã phiên | Ứng dụng lỗi có thể không gửi nhật ký; cần đối soát lưu tiến độ và giám sát kỹ thuật |

Chốt mẫu số từ tập đủ điều kiện, quy tắc đủ tuổi và cách xử lý người không làm bài đánh giá. Với hợp đồng minh họa này, người đã đủ 28 ngày nhưng không làm bài không được tính vào tử số đạt; cần báo thêm tỷ lệ tham gia đánh giá để nhận ra giới hạn của phép đo. Hoàn tất bài luyện vẫn là đại diện cần kiểm chứng. Có thể bổ sung tỷ lệ phản ánh quá tải thông báo nếu đó là rủi ro của sáng kiến, nhưng chưa đặt ngưỡng số khi thiếu dữ liệu nền.

### Đáp án bài tập 2

Dữ kiện cho thấy mối liên hệ giữa hoàn tất hồ sơ và gia hạn trong tập quan sát. Người có nhu cầu cao có thể vừa điền hồ sơ sớm vừa gia hạn; chưa biết ép điền thêm thông tin có tạo giá trị hay chỉ tạo ma sát. Có thể kiểm chứng một luồng chỉ thu thập thông tin thực sự cần để cá nhân hóa giá trị, so với luồng hiện tại. Kết quả là tỷ lệ gia hạn trong tập đủ điều kiện đã tới kỳ; dẫn dắt có thể là tỷ lệ người hoàn tất tác vụ cốt lõi được cá nhân hóa trong cửa sổ sớm. Hai bảo vệ có thể là tỷ lệ bỏ dở làm quen và tỷ lệ phản ánh yêu cầu dữ liệu không cần thiết. Cần tối thiểu hóa dữ liệu thu thập, không coi điền nhiều trường là giá trị tự thân.

### Đáp án bài tập 3

```text
Cộng tác sớm:
A = 320/800 = 40%; B = 400/800 = 50%; chênh lệch +10 điểm phần trăm.

Duy trì tuần 5:
A = 240/800 = 30%; B = 248/800 = 31%; chênh lệch +1 điểm phần trăm.

Lỗi lưu:
A = 50/10.000 = 0,5%; B = 120/12.000 = 1,0%; chênh lệch +0,5 điểm phần trăm.
```

B vi phạm cả trần 0,8% lẫn giới hạn tăng 0,2 điểm phần trăm, nên không mở rộng theo quy tắc đã chốt. Cộng tác sớm tốt hơn không cho phép bỏ qua bảo vệ. Chênh lệch duy trì là điểm ước lượng; cần đánh giá độ bất định, thiết kế thử nghiệm và mức cải thiện có ý nghĩa trước khi kết luận hiệu quả. Không thể lấy việc hai nhánh đều đủ tuổi làm bằng chứng rằng chênh lệch nhỏ chắc chắn là tác động thật.

### Đáp án bài tập 4

Một hợp đồng phù hợp:

| Vai trò | Hợp đồng đo và nguồn |
|---|---|
| Kết quả | Đơn vị người; số người có ít nhất một lượt tham dự được cơ sở xác nhận trong khoảng từ đăng ký đến trước đủ 28 × 24 giờ chia toàn bộ người đủ điều kiện đã đủ 28 ngày. Đối soát đăng ký với sổ điểm danh, không chỉ lấy người đã đặt lớp |
| Dẫn dắt | Đơn vị người; số người đặt thành công ít nhất một lớp trong khoảng từ đăng ký đến trước đủ 7 × 24 giờ chia toàn bộ người đủ điều kiện đã đủ 7 ngày. Đối soát danh sách đăng ký với nhật ký đặt lớp, mỗi người chỉ tính một lần |
| Bảo vệ | Đếm sự cố đã xác minh luồng mới tự gửi lời mời thiếu xác nhận, không bắt buộc có mẫu số vì đây là số sự cố. Kiểm tra từ khi bật đến khi kết thúc thí điểm; đối soát nhật ký gửi, bằng chứng xác nhận và phản hồi hỗ trợ; báo riêng độ phủ nhật ký |

Quy ước thời gian dùng dấu thời gian máy chủ UTC. Tỷ lệ đặt sớm = (300 + 100) / (600 + 200) = **50%**, vì cả L và M đều đủ 7 ngày. Tỷ lệ tham dự = 150 / 600 = **25%**, chỉ gồm L; dùng 150 / 800 = 18,75% sẽ gán sai M chưa đến hạn thành thất bại. Đặt lớp không đồng nghĩa với tham dự vì người dùng vẫn có thể hủy hoặc không đến.

| Tình huống | Quy tắc phản ứng và người xử lý |
|---|---|
| Nhật ký chỉ phủ 60% | Chưa xác minh bảo vệ, không mở rộng ngay; kỹ thuật và người phụ trách dữ liệu khôi phục, đối soát bằng chứng xác nhận với nhật ký gửi |
| Xác minh có lời mời tự gửi trái quy tắc | Tạm dừng phần gửi liên quan theo quy tắc đã chốt; phụ trách kỹ thuật và người chịu trách nhiệm quyền riêng tư xử lý sự cố |
| Dữ liệu đã đủ, chưa thấy vi phạm nhưng chưa có bằng chứng tác động | PM không tuyên bố luồng mới gây tăng tham dự; cùng nhà phân tích thiết kế so sánh phù hợp và tiêu chí đánh giá trước khi quyết định mở rộng |

Số sự cố xác nhận bằng 0 hiện tại không đủ chứng minh an toàn khi bằng chứng còn thiếu. Đợt không có đối chứng chỉ mô tả mức quan sát 25%, chưa cho biết nó cao hơn bao nhiêu **do** luồng gợi ý.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào cùng một tỷ lệ duy trì có thể là kết quả ở cấp đội nhưng là dẫn dắt ở cấp chiến lược?
2. Một bảng theo dõi cập nhật mỗi phút có làm chỉ số duy trì tuần 5 trở thành chỉ số dẫn dắt cho chính mục tiêu duy trì tuần 5 không? Vì sao?
3. “Phát hành ba luồng hướng dẫn” khác “người mới hoàn tất tác vụ cốt lõi” ở điểm nào khi đánh giá OKR?
4. Nếu bảo vệ lỗi lưu yêu cầu vừa dưới trần tuyệt đối vừa dưới mức tăng cho phép, tại sao đạt một điều kiện vẫn chưa đủ?
5. Vì sao hai nhánh đều đủ tuổi quan sát vẫn có thể chưa đủ bằng chứng kết luận một chênh lệch nhỏ là tác động thật?
6. Nếu sự kiện thành công giảm đồng thời hệ thống ghi nhận bị gián đoạn, nên ưu tiên kiểm tra điều gì trước khi đổi lộ trình?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Duy trì tuần 5 là kết quả của mục tiêu hình thành thói quen sau làm quen; nó có thể là dẫn dắt cho gia hạn năm sau nếu có cơ chế và bằng chứng phù hợp. Vai trò phụ thuộc mục tiêu và thời gian, không chỉ tên chỉ số.
2. Không. Tốc độ cập nhật bảng không rút ngắn cửa sổ cần quan sát; nhóm phải đủ 35 ngày mới có kết quả tuần 5 hoàn chỉnh. Nó chỉ có thể dẫn dắt cho một kết quả muộn hơn, nếu quan hệ đó được kiểm chứng.
3. Phát hành ba luồng là đầu ra công việc của đội, chưa cho biết người dùng có nhận giá trị. Hoàn tất tác vụ là hành vi có thể gần giá trị hơn nhưng vẫn phải kiểm tra định nghĩa, chất lượng và quan hệ với kết quả đích trước khi coi là thành công.
4. Hai điều kiện dùng phép **và** để giữ cả mức chất lượng tối thiểu lẫn mức suy giảm chấp nhận được so với A. Vượt bất kỳ giới hạn nào đều vi phạm theo hợp đồng; không lấy một điều kiện đạt để bù cho điều kiện còn lại.
5. Đủ tuổi chỉ tránh đánh giá quá sớm. Độ bất định còn phụ thuộc cỡ mẫu, biến động, thiết kế và phương pháp phân tích; cần đối chiếu cả ý nghĩa thực tế, không chỉ nhìn điểm ước lượng.
6. Kiểm tra độ đầy đủ, nguồn đối soát và thay đổi định nghĩa sự kiện trước. Sự kiện thiếu có thể tạo giảm giả; chưa xác minh phép đo thì chưa đủ căn cứ kết luận nhu cầu người dùng đã đổi, đồng thời vẫn phải xử lý tác hại thật nếu có bằng chứng độc lập.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chỉ số có vai trò gắn với đúng mục tiêu, đối tượng và thời gian, không phân loại chỉ theo tên.
- [ ] Bộ chỉ số có kết quả đích, tín hiệu sớm với cơ chế giải thích được và bảo vệ cho đánh đổi đáng lo nhất.
- [ ] Tử số, mẫu số và đơn vị phân tích được viết để hai người có thể tính ra cùng kết quả.
- [ ] Tập đủ điều kiện và loại trừ được chốt trước can thiệp; không bỏ đối tượng thất bại chỉ vì họ không hoàn tất làm quen.
- [ ] Cửa sổ có điểm bắt đầu, độ dài và quy tắc thời gian; người chưa đủ tuổi không bị gán thành thất bại.
- [ ] Bot, dữ liệu mẫu và các lần thử lại được xử lý bằng quy tắc khử trùng lặp có thể kiểm tra.
- [ ] Bảng kết quả ghi cả tỷ lệ lẫn tử số, mẫu số và phân biệt điểm phần trăm với thay đổi tương đối.
- [ ] Ngưỡng bảo vệ, điều kiện dừng, người xử lý và cách ứng phó khi thiếu dữ liệu đã được thống nhất trước khi đọc kết quả.
- [ ] Phép đo được đối soát, có độ phủ và thời điểm cập nhật; số 0 được phân biệt với không có dữ liệu.
- [ ] Quyết định ghi mức chắc chắn, giới hạn nhân quả, phân đoạn cần kiểm tra và cách tách phiên bản sau sửa lỗi.

## Kết luận

Một bộ chỉ số tốt kể được ba phần của cùng một câu chuyện: **chúng ta muốn tạo ra kết quả gì, tín hiệu sớm nào cho thấy cơ chế đang hoạt động, và giới hạn nào không được vượt qua**. Chỉ số kết quả giữ đội gần giá trị thực; chỉ số dẫn dắt giúp học và điều chỉnh sớm; chỉ số bảo vệ ngăn việc tối ưu một chiều.

Trước khi dùng bộ chỉ số để ưu tiên tính năng, chốt OKR hoặc quyết định ra mắt, hãy kiểm tra: mục tiêu và đối tượng đã rõ, mẫu số không bỏ người thất bại, cửa sổ đủ chín, giả thuyết nhân quả được nói đúng mức và mỗi cảnh báo có người chịu trách nhiệm hành động. Nếu thiếu một trong các điều này, thêm biểu đồ thường không giải quyết được vấn đề.

## Tài liệu tham khảo

1. [Google Research — Measuring the User Experience on a Large Scale: User-Centered Metrics for Web Applications](https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/). Tra cứu khung HEART và quá trình nối mục tiêu với tín hiệu, chỉ số trải nghiệm người dùng; hữu ích khi chọn đại diện cho giá trị thay vì chỉ dùng số liệu sẵn có.
2. [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/). Tra cứu phân nhóm chỉ số chất lượng dữ liệu, tiêu chí đánh giá tổng thể, chẩn đoán và bảo vệ; xem lưu ý khi đọc kết quả sớm và theo dõi suy giảm trong thử nghiệm.
3. [GOV.UK Service Manual — How to set performance metrics for your service](https://www.gov.uk/service-manual/measuring-success/how-to-set-performance-metrics-for-your-service). Tra cứu cách đi từ mục đích dịch vụ, lợi ích và giả thuyết đến phép đo, nguồn dữ liệu và bối cảnh diễn giải; áp dụng kết hợp chỉ số với nghiên cứu người dùng.
