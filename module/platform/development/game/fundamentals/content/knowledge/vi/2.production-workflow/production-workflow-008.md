# Kiểm soát mở rộng phạm vi và tiêu chí hoàn thành

> **Trọng tâm bài học:** giữ một bản game đủ trọn vẹn để kiểm chứng trải nghiệm đã chọn, đồng thời làm rõ cái giá của mỗi thay đổi. **Nguyên tắc cốt lõi:** thay đổi phải đi kèm quyết định về phạm vi, năng lực và bằng chứng nghiệm thu; viết xong mã hay hết thời gian đều chưa đủ để gọi bản dựng là hoàn thành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Lập đường cơ sở phạm vi cho một mốc game, có phần bao gồm và phần loại trừ rõ ràng.
- Phân loại yêu cầu mới thành thay đổi phạm vi, sửa lỗi hoặc làm rõ cam kết cũ bằng bằng chứng.
- Tính tác động của thay đổi lên từng nhóm năng lực, kể cả tích hợp và kiểm thử.
- Phân biệt tiêu chí chấp nhận tính năng, chuẩn hoàn thành chung và điều kiện bàn giao bản dựng.
- Viết quyết định thêm, đổi, hoãn hoặc bỏ tính năng mà vẫn giữ mục tiêu trải nghiệm.

## 1. Phạm vi cần được mô tả theo một mốc cụ thể

Ý tưởng game thường rộng hơn sản phẩm đội ngũ có thể hoàn thành trong lần thử đầu. “Một game khám phá có nhiều hòn đảo” có thể gợi ra bản đồ, nhiệm vụ, lưu tiến trình, thời tiết và chơi hợp tác. Nếu chưa chọn điểm dừng, mỗi ý tưởng mới dễ được hiểu là một phần đương nhiên của dự án.

**Phạm vi của một mốc** là tập đầu ra và giới hạn mà nhóm đã chọn để đạt một mục tiêu trong điều kiện xác định. Một mốc có thể là nguyên mẫu nội bộ, bản chơi thử, bản đại diện chất lượng hoặc bản phát hành. Không được dùng bộ cam kết của loại bản dựng này để kết luận cho loại khác.

Một đường cơ sở phạm vi có ích cần trả lời được:

| Thành phần | Câu hỏi cần chốt | Ví dụ mô tả kiểm chứng được |
| --- | --- | --- |
| Mục tiêu | Mốc này giúp nhóm ra quyết định gì? | Người thử có đọc được mục tiêu thu thập rồi tự chọn đường đi không? |
| Vòng chơi | Người chơi bắt đầu, hành động và kết thúc ra sao? | Vào màn, thu ba vật phẩm, kích hoạt trạm, thắng hoặc hết giờ |
| Tính năng | Những khả năng nào phải có để vòng chơi hoạt động? | Di chuyển, nhặt, phản hồi, thắng/thua, chơi lại |
| Nội dung | Có bao nhiêu màn, vật thể, loại tương tác? | Một màn cố định, ba vật phẩm, một trạm |
| Nền tảng | Chạy ở đâu, dùng đầu vào gì? | Windows, bàn phím, chơi đơn cục bộ |
| Chất lượng | Điều gì không được vi phạm? | Không mất trạng thái khi chơi lại; không bắt nhận biết mục tiêu chỉ bằng màu |
| Bằng chứng | Nhóm kiểm tra và lưu kết quả bằng gì? | Mã bản dựng, ca kiểm thử, ghi nhận chơi thử trên máy đích |
| Ngoài phạm vi | Cái gì chưa được hứa cho mốc này? | Chưa có mạng, lưu tiến trình, bản điện thoại hoặc màn thứ hai |

Ghi rõ ngoài phạm vi giúp bảo vệ cả người thực hiện lẫn người chờ kết quả. Nó không có nghĩa ý tưởng bị bỏ vĩnh viễn. Ý tưởng có thể nằm trong danh sách xem xét cho mốc sau, nhưng chưa trở thành cam kết của bản hiện tại.

Đường cơ sở cũng cần **phiên bản và người có quyền quyết định**. Nếu một người sửa bản thiết kế, người khác sửa bảng công việc, còn người trình diễn dùng lời hứa cũ, nhóm sẽ kiểm tra ba phạm vi khác nhau. Với nhóm nhỏ, một hồ sơ mốc được liên kết từ bảng việc thường đủ; không cần tạo quy trình giấy tờ nặng chỉ để chấp thuận một thay đổi nhỏ.

[Unity Learn về lập phạm vi nguyên mẫu](https://learn.unity.com/pathway/creative-core/unit/prototyping/tutorial/plan-and-scope-your-prototype-3?version=6.3) hướng dẫn bắt đầu từ các tương tác thiết yếu và phụ thuộc của chúng. Bài học này dùng ý đó để xây một cách ghi nhận và quyết định thay đổi cho dự án nhỏ; các biểu mẫu và con số dưới đây là ví dụ tự xây dựng.

## 2. Nhận diện mở rộng phạm vi mà không ngăn việc học hỏi

### 2.1. Khi một ý tưởng nhỏ kéo theo cả hệ thống

**Mở rộng phạm vi không kiểm soát** xuất hiện khi nhóm nhận thêm cam kết nhưng không cập nhật rõ nguồn lực, thời gian, phần bị thay thế hoặc điều kiện nghiệm thu.

Trong game, phần việc nhìn thấy thường nhỏ hơn chuỗi phụ thuộc thực tế:

- “Thêm một loại vật phẩm” có thể cần luật nhặt, hình ảnh, phản hồi, hướng dẫn, lưu dữ liệu và kiểm tra tương tác với vật phẩm cũ.
- “Thêm bản điện thoại” kéo theo cảm ứng, bố cục, hiệu năng, tỉ lệ màn hình, vòng đời ứng dụng và phân phối.
- “Cho hai người cùng chơi” có thể thay đổi quyền sở hữu trạng thái, điều kiện thắng, camera, kết nối và cách xử lý một người rời phiên.
- “Lưu điểm cao” cần chốt lưu ở đâu, dữ liệu hỏng xử lý ra sao, giá trị có được tin cậy không và khi nào được ghi.

Không cộng hết các hệ thống đó vào mọi game một cách máy móc. Hãy xác định phụ thuộc thật của phiên bản được đề nghị. Điểm quan trọng là **không chấp nhận ước lượng chỉ dựa trên nút hoặc hiệu ứng xuất hiện trên màn hình**.

### 2.2. Bốn loại yêu cầu dễ bị gọi nhầm

| Loại | Cách nhận diện | Cách xử lý phù hợp |
| --- | --- | --- |
| Sửa lỗi | Hành vi hiện có vi phạm cam kết đã được chốt | Ghi lỗi, xác định ảnh hưởng và đưa vào dự báo công việc còn lại |
| Làm rõ | Cam kết cũ có nhiều cách hiểu; cần chọn một cách để thực hiện thống nhất | Ghi quyết định và bổ sung ca biên; đánh giá nếu việc làm rõ làm lộ thêm khối lượng |
| Thay đổi phạm vi | Thêm, bỏ hoặc đổi khả năng, nội dung, nền tảng hay mức chất lượng đã cam kết | Phân tích lựa chọn và xin quyết định của đúng người phụ trách |
| Cải thiện nội bộ | Thay cấu trúc mã hoặc quy trình nhưng giữ hành vi bên ngoài đã chốt | Ước lượng lợi ích, rủi ro và kiểm tra hồi quy; không coi là miễn phí |

Ví dụ, nếu hồ sơ đã yêu cầu người chơi nhận ra vật phẩm bằng biểu tượng và màu, bản dựng chỉ có màu là lỗi thiếu cam kết. Nếu hồ sơ chưa từng chọn lưu tiến trình, “lưu sau khi thoát” là yêu cầu mới. Cùng một câu nói có thể thuộc loại khác ở một dự án khác; phải đối chiếu đường cơ sở, không quyết định theo cảm giác.

**Lỗi vẫn tiêu tốn năng lực.** Gọi một việc là sửa lỗi không làm thời gian sửa, tích hợp hoặc kiểm tra biến mất. Ngược lại, gọi một lỗi chặn vòng chơi là “tính năng cho bản sau” không làm bản hiện tại đạt tiêu chí.

### 2.3. Đo phạm vi đang trôi bằng dấu hiệu thực tế

Các dấu hiệu nên khiến nhóm dừng để đối chiếu lại gồm:

- Số hạng mục bắt đầu tăng trong khi số hạng mục có bằng chứng hoàn thành không tăng tương ứng.
- Bản thiết kế có khả năng mới nhưng bảng công việc không ghi phần kiểm tra cho khả năng đó.
- Nhiều tính năng được gọi là “chỉ còn tích hợp”, nhưng chưa từng cùng chạy trong một bản dựng.
- Nền tảng hoặc loại đầu vào tăng, còn kế hoạch kiểm thử giữ nguyên.
- Phần dự phòng liên tục được dùng để thêm nội dung thay vì hấp thụ bất định.
- Tiêu chí hoàn thành được sửa sau khi bản dựng thất bại, chỉ để bảng tiến độ chuyển xanh.

Không cần biến số lượng tính năng thành mục tiêu. Một tính năng mạng có thể lớn hơn nhiều hạng mục giao diện. Những dấu hiệu trên là lời nhắc kiểm tra, không phải công thức tự động kết luận dự án tốt hay xấu.

## 3. Ba lớp tiêu chí hoàn thành phải được phân biệt

### 3.1. Tiêu chí chấp nhận của một tính năng

Tiêu chí chấp nhận mô tả **hành vi cụ thể mà tính năng phải thực hiện**. Viết từ tình huống và kết quả quan sát được, không chỉ từ hoạt động của người lập trình.

Ví dụ cho nhặt pin:

- Khi nhân vật chạm một pin còn tồn tại trong trạng thái đang chơi, pin biến mất và bộ đếm tăng đúng một.
- Khi nhân vật tiếp tục đứng ở vị trí pin đã nhặt, bộ đếm không tăng thêm.
- Khi ván đã thắng hoặc thua, va chạm với pin không làm thay đổi kết quả.
- Khi bắt đầu lại ván, pin và bộ đếm trở về giá trị khởi đầu.

“Đã viết hàm nhặt” là mô tả việc làm. “Bộ đếm tăng đúng một và không thể nhận lặp cùng vật phẩm” mới mô tả kết quả cần kiểm tra.

### 3.2. Chuẩn hoàn thành chung của nhóm

Một nhóm có thể dùng **Definition of Done**, thường gọi là DoD, để thống nhất mức chất lượng chung cho phần việc được coi là hoàn thành. Theo [Scrum Guide](https://scrumguides.org/scrum-guide.html), DoD mô tả trạng thái chất lượng cần đạt của một Increment. Khi áp dụng Scrum, công việc chưa đạt DoD chưa được tính là phần của Increment. Bài này chỉ tham khảo khái niệm đó, không tuyên bố các biểu mẫu bên dưới là toàn bộ Scrum.

Với một nguyên mẫu nhỏ, nhóm có thể thống nhất rằng một tính năng chỉ hoàn thành khi:

1. Đạt tiêu chí chấp nhận và ca biên đã ghi.
2. Được tích hợp với vòng chơi hiện tại, không chỉ chạy riêng trong cảnh thử.
3. Có kết quả kiểm tra trên bản xuất phù hợp, nếu hành vi phụ thuộc môi trường chạy.
4. Không làm hỏng ca hồi quy liên quan.
5. Tài nguyên dùng đúng quy ước và quyền sử dụng của dự án.
6. Thông tin hướng dẫn hoặc ghi chú thay đổi được cập nhật khi hành vi thay đổi.
7. Người kiểm tra biết chính xác bản dựng và kết quả được dùng để kết luận.

Đây là bộ quy ước minh họa. Không nên sao chép vào mọi dự án nguyên xi. Game có dịch vụ trực tuyến, tài khoản, thanh toán hoặc lưu dữ liệu cần các điều kiện tương ứng; nguyên mẫu giấy lại có đầu ra khác. Điều kiện bắt buộc của tổ chức hay nền tảng vẫn phải được tôn trọng.

### 3.3. Điều kiện bàn giao của cả bản dựng

Một bản dựng là tổng hợp nhiều tính năng, cấu hình và tài nguyên. Từng thẻ công việc đã đóng chưa bảo đảm người khác tải, mở và hoàn thành một ván được.

Điều kiện bàn giao có thể bao gồm:

- Đúng phạm vi và đúng nền tảng đã công bố cho mốc.
- Có đường đi từ khởi động đến chơi, kết thúc và bắt đầu lại hoặc thoát.
- Không còn lỗi thuộc mức chặn bàn giao theo phân loại đã thống nhất.
- Có danh sách hạn chế đã biết, cách chạy và cấu hình thử.
- Những yêu cầu chất lượng áp dụng cho mốc đã có bằng chứng.
- Bản dựng, hồ sơ phạm vi và bản ghi kiểm tra trỏ về cùng một phiên bản.

Đối với bản đưa lên cửa hàng, còn phải kiểm tra yêu cầu của kênh phân phối. Chẳng hạn, [Steamworks Review Process](https://partner.steamgames.com/doc/store/review_process) mô tả bước đối chiếu bản dựng với thông tin và tính năng đã công bố. Đạt tiêu chí nội bộ không tự thay thế bước xét duyệt của nền tảng, và được xét duyệt cũng không chứng minh game đã đạt mục tiêu trải nghiệm của nhóm.

Một lỗi nhỏ có thể được chấp nhận như hạn chế đã biết nếu không vi phạm điều kiện bắt buộc và đúng người có quyền chấp nhận rủi ro đã quyết định. Không tự cho phép bỏ qua lỗi làm mất dữ liệu, ngăn hoàn tất vòng chơi hoặc vi phạm điều kiện bắt buộc chỉ vì ngày trình diễn đến gần.

## 4. Xử lý thay đổi bằng một vòng quyết định ngắn

### 4.1. Ghi yêu cầu trước khi biến thành công việc

Phiếu thay đổi không cần dài. Nó cần đủ để người quyết định thấy được mục đích và cái giá của các lựa chọn.

```yaml
change_id: CR-014
milestone: M1
baseline_version: scope-03
request: Thêm lưu điểm cao trên máy
reason: Nhóm muốn so sánh kết quả giữa các lần chơi
current_commitment: Bản thử một ván, không lưu sau khi thoát
classification: Thay đổi phạm vi
options:
  - Hoãn sang mốc sau
  - Thay một hạng mục tùy chọn chưa bắt đầu
impact_to_estimate:
  - Quy tắc ghi và đọc điểm
  - Phản hồi giao diện
  - Dữ liệu trống hoặc không hợp lệ
  - Kiểm thử sau đóng và mở lại ứng dụng
decision_state: Đang phân tích, chưa được triển khai
```

Trạng thái “đang phân tích” phải khác “đã nhận làm”. Nếu chưa đủ dữ kiện, nhóm có thể dành một khoảng thời gian giới hạn để khảo sát. Thời gian khảo sát cũng là công việc và phải được tính vào kế hoạch; việc khảo sát thành công không tự cấp quyền xây cả tính năng.

### 4.2. Luồng quyết định có kiểm tra tác động

```mermaid
flowchart TD
    A["Nhận đề nghị thay đổi"] --> B["Đối chiếu mục tiêu và đường cơ sở"]
    B --> C["Phân loại lỗi, làm rõ hoặc phạm vi mới"]
    C --> D["Liệt kê phụ thuộc và bằng chứng cần bổ sung"]
    D --> E["Ước lượng phần việc còn lại theo vai trò"]
    E --> F{"Có giữ được mục tiêu và điều kiện bắt buộc?"}
    F -->|"Không"| G["Hoãn, từ chối hoặc đổi mục tiêu bằng quyết định mới"]
    F -->|"Có"| H["So sánh thêm, đổi hoặc bớt hạng mục"]
    H --> I["Người phụ trách chốt phương án và phiên bản"]
    I --> J["Cập nhật phạm vi, việc làm và ca kiểm tra"]
    J --> K["Thực hiện rồi nghiệm thu trên bản dựng"]
    K --> L["Ghi kết quả và hạn chế còn lại"]
```

Luồng này không yêu cầu mọi đề nghị đều phải được duyệt. Chỉ cần kết luận rõ: nhận vào mốc nào, khảo sát đến đâu, hoãn đến khi nào có dữ kiện, hoặc không làm vì lý do gì.

### 4.3. Đổi một tính năng phải tính cả chi phí tháo bỏ

Cách nói “thêm một thì bỏ một” hữu ích để nhắc về giới hạn, nhưng số lượng thẻ không phản ánh khối lượng.

Nếu tính năng bỏ đi chưa bắt đầu, có thể thu hồi phần ước lượng còn lại. Nếu nó đã được tích hợp, bỏ đi có thể cần xóa nút, sửa màn, chuyển dữ liệu và kiểm tra hồi quy. Phần giờ đã dùng là chi phí đã phát sinh, không được ghi lại thành năng lực tương lai.

Một quyết định đổi phạm vi nên ghi:

- Phần việc nào chưa làm được hủy thật sự.
- Phần đã làm nào giữ lại hoặc phải tháo ra.
- Phụ thuộc nào đổi theo.
- Ca kiểm tra và tài liệu nào phải cập nhật.
- Người nào được thông báo về lời hứa đã thay đổi.

Tài nguyên có sẵn hoặc mua từ kho nội dung cũng không làm tích hợp miễn phí. Vẫn phải kiểm tra tính phù hợp, quyền sử dụng, tỉ lệ, hiệu năng và phản hồi trong game.

## 5. Dùng năng lực còn lại để kiểm tra phương án

Với từng vai trò hoặc năng lực đang là điểm nghẽn, có thể dùng phép đối chiếu đơn giản:

```text
Phần có thể phân bổ thêm
  = Năng lực còn khả dụng
  - Công việc còn lại đã chọn
  - Dự phòng cần giữ
```

Tất cả đại lượng phải cùng đơn vị, cùng khoảng thời gian và dựa trên công việc **còn lại**, không phải tổng ước lượng lúc khởi đầu. Nếu một người vừa làm mỹ thuật vừa kiểm tra, hai nhiệm vụ đó dùng chung quỹ thời gian của người ấy; không được đếm thành hai nguồn lực độc lập.

Ước lượng không phải lời cam kết chắc chắn. Với công việc chưa rõ, ghi khoảng và nguyên nhân bất định. Chỉ so sánh tổng giờ của cả nhóm có thể che mất điểm nghẽn: dư thời gian thiết kế không tự giải quyết được một phụ thuộc mạng chỉ một người biết xử lý.

Có bốn lựa chọn thường gặp:

| Lựa chọn | Khi nào có thể phù hợp | Điều phải ghi lại |
| --- | --- | --- |
| Thêm | Có giá trị cho mục tiêu và đủ năng lực sau dự phòng | Tác động, ca kiểm tra, người thực hiện |
| Đổi | Hạng mục cũ ít giá trị hơn và có phần việc thu hồi được | Phần hủy, phần tháo bỏ, chênh lệch theo vai trò |
| Hoãn | Ý tưởng tốt nhưng chưa cần cho quyết định hiện tại | Mốc hoặc điều kiện xem xét lại; không hứa ngày chưa được xác nhận |
| Thu hẹp hoặc dừng mốc | Cam kết hiện tại không còn khả thi hay mất ý nghĩa | Mục tiêu mới, phạm vi mới và người chấp thuận |

Không nên dùng việc hạ chất lượng bắt buộc làm “lựa chọn thứ năm” mặc định. Cắt số màn có thể vẫn giữ nguyên vòng chơi để thử. Cắt bước ngăn nhận thưởng lặp hoặc bỏ kiểm tra bản xuất lại có thể làm kết quả thử không đáng tin.

## 6. Sản phẩm mẫu: hồ sơ kiểm soát phạm vi “Gác đèn”

Đây là **kịch bản học tập giả định**, không phải báo cáo về một game đã được xây dựng hoặc kiểm thử thật. Các giờ công, mã bản dựng và biên bản dưới đây là dữ liệu minh họa để luyện ra quyết định. Sản phẩm của ví dụ là một hồ sơ phạm vi, thay đổi và nghiệm thu hoàn chỉnh cho nhóm nhỏ.

### 6.1. Đường cơ sở M1

Nhóm hai người chuẩn bị một bản chơi thử nội bộ:

- **Mục tiêu:** quan sát xem người mới có hiểu việc thu đủ pin rồi trở về trạm trong một lượt chơi ngắn hay không.
- **Game:** một màn 2D nhìn từ trên xuống, chơi đơn cục bộ.
- **Luật:** trong 60 giây chơi, thu ba pin và nhấn E tại trạm để bật đèn. Mỗi pin được nhận tối đa một lần. Chỉ kích hoạt trạm khi đã đủ ba pin.
- **Thứ tự ở biên thời gian:** hành động kích hoạt hợp lệ được xử lý trước khi xét hết giờ trong cùng bước mô phỏng. Nếu không có hành động hợp lệ, bộ đếm về 0 thì thua. Quy ước này phải được áp dụng nhất quán trong kiểm tra.
- **Điều khiển:** WASD để đi, E để tương tác, Esc để tạm dừng. Khi tạm dừng hoặc ứng dụng mất tiêu điểm, thời gian chơi không giảm.
- **Kết thúc:** thắng/thua hiển thị kết quả; nút chơi lại đưa nhân vật, ba pin, bộ đếm và trạm về đầu ván.
- **Đích bàn giao:** bản Windows chạy bằng bàn phím, một máy phát triển và một máy thử độc lập của nhóm; kèm hướng dẫn chạy và hạn chế đã biết.
- **Ngoài phạm vi:** mạng, lưu sau khi thoát, cảm ứng, gamepad, màn thứ hai, thành tích, cửa hàng và phát hành thương mại.

Các mục đã chọn:

| Mã | Đầu ra M1 | Tiêu chí trọng yếu |
| --- | --- | --- |
| F01 | Khởi động và di chuyển trong màn | Vào được màn từ menu; không đi qua vùng chặn |
| F02 | Nhặt ba pin | Mỗi pin chỉ tăng bộ đếm một lần; đủ ba pin mới cho kích hoạt trạm |
| F03 | Đồng hồ, tạm dừng, kết thúc, chơi lại | Đúng thứ tự ở biên; trạng thái cuối không nhận thêm hành động; chơi lại sạch |
| F04 | Phản hồi có thể đọc được | Pin/trạm có hình dạng hoặc biểu tượng kèm màu; thông báo thiếu pin rõ; tiếng nhặt/xác nhận có phản hồi nhìn tương ứng |
| F05 | Bản xuất và hồ sơ thử | Mở được trên máy thử; người khác biết cách chạy và đối chiếu kết quả |
| W06 | Một lớp trang trí đảo | Tùy chọn, chưa bắt đầu; không được làm khó đọc pin hoặc đường đi |

Hồ sơ M1 do người phụ trách sản phẩm của nhóm chốt cùng người thực hiện. Trong nhóm hai người này, Mai kiêm nhiệm vai trò đó; Lan chịu trách nhiệm ước lượng và xử lý phần lập trình. Vai trò quyết định không làm tăng quỹ giờ của Mai.

### 6.2. Năng lực còn lại tại lúc chốt

Mọi con số trong bảng là **giờ-người còn lại**. Phần kiểm tra của Mai đã nằm trong quỹ của Mai, không có người kiểm tra thứ ba.

| Thành phần | Lan: lập trình/tích hợp | Mai: thiết kế/mỹ thuật/kiểm tra |
| --- | ---: | ---: |
| Năng lực còn khả dụng đến mốc | 24 | 20 |
| Việc đã chọn còn lại, gồm cả bản xuất và kiểm tra | 18 | 14 |
| Phần chưa phân bổ | 6 | 6 |
| Dự phòng nhóm quyết định giữ tối thiểu | 4 | 4 |
| Phần có thể phân bổ thêm trước khi chạm dự phòng | 2 | 2 |

Trong 18 giờ của Lan và 14 giờ của Mai, W06 chiếm lần lượt 1 và 3 giờ. W06 chưa bắt đầu nên nếu hủy, đúng phần việc còn lại đó được thu hồi. Các hạng mục khác bao gồm vòng chơi cơ bản, hướng dẫn, bản xuất và kiểm tra, không chỉ mã chức năng.

### 6.3. Bốn đề nghị và quyết định đầu tiên

| Mã thay đổi | Đề nghị | Khối lượng tăng còn lại theo Lan/Mai | Quyết định cho M1 |
| --- | --- | --- | --- |
| CR01 | Lưu kỷ lục thời gian hoàn tất trên máy; ít giây chơi hơn là tốt hơn | 3/2 giờ, gồm quy tắc so sánh, ghi/đọc, giao diện và ca dữ liệu trống | Hoãn; không phục vụ trực tiếp phép thử hiểu vòng chơi và vượt phần có thể phân bổ của Lan |
| CR02 | Chơi hợp tác trực tuyến | Chưa đủ tin cậy; khảo sát sơ bộ nêu 8–14/6–10 giờ và nhiều phụ thuộc chưa rõ | Không nhận vào M1; nếu cần, mở mốc khảo sát riêng bằng quyết định khác |
| CR03 | Pin đang chỉ phân biệt bằng màu | 2/2 giờ để sửa phản hồi và kiểm tra | Sửa lỗi F04; cam kết cũ đã yêu cầu thêm hình dạng/biểu tượng |
| CR04 | Thay lớp trang trí đảo bằng âm nền tùy chọn | Bỏ phần chưa làm 1/3 giờ, thêm phần còn lại 1/3 giờ | Chấp nhận đổi, chưa được bắt đầu cho đến khi hồ sơ và bảng việc cập nhật |

CR02 không có nghĩa nhóm đã duyệt một khảo sát hoặc duyệt ngân sách làm mạng. Nó được loại khỏi mốc hiện tại vì làm thay đổi bản chất phạm vi, trong khi mục tiêu M1 có thể kiểm tra bằng chơi đơn.

Sau CR03 và CR04:

```text
Lan: 18 + 2 - 1 + 1 = 20 giờ còn phải làm
Mai: 14 + 2 - 3 + 3 = 16 giờ còn phải làm

Phần chưa phân bổ:
Lan: 24 - 20 = 4 giờ
Mai: 20 - 16 = 4 giờ
```

Như vậy nhóm giữ đúng mức dự phòng đã chọn. CR04 là đổi phạm vi có kiểm soát, không phải thêm âm nền rồi vẫn giữ phần trang trí cũ trong kế hoạch. Nếu phần trang trí đã được làm một nửa, nhóm phải tính lại phần còn thu hồi được thay vì dùng nguyên 1/3 giờ.

### 6.4. Bộ nghiệm thu gắn với bản dựng

Nhóm ghi ba lớp riêng:

**Tiêu chí chấp nhận tính năng:** F01–F05 có hành vi và ca biên tương ứng. Ví dụ F03 phải kiểm tra thắng, thua, tạm dừng, mất tiêu điểm và khởi động lại từ cả hai trạng thái kết thúc.

**Chuẩn hoàn thành chung:** hành vi đạt ca đã chọn, được tích hợp trong vòng chơi; dữ liệu khởi đầu lặp lại đúng; hướng dẫn phù hợp; có người kiểm tra và mã bản dựng trong bản ghi. Phần cập nhật tài nguyên không được làm mất các yêu cầu đọc thông tin đã chốt ở F04.

**Điều kiện bàn giao M1:** đủ F01–F05, không có lỗi chặn vòng chơi trong các ca nghiệm thu, mở và chơi lại được trên máy thử độc lập, hồ sơ phạm vi khớp bản dựng. Hạng mục tùy chọn chỉ được đưa vào khi đã đạt cùng chuẩn kiểm tra liên quan.

Ma trận kiểm tra tối thiểu của ví dụ:

| Ca | Chuẩn bị/hành động | Kết quả cần có |
| --- | --- | --- |
| T01 | Khởi động bản xuất trên máy thử và chọn chơi | Vào màn với 60 giây, 0 pin đã nhận và ba pin trên bản đồ |
| T02 | Nhặt một pin rồi đi qua lại vị trí đó | Chỉ tăng bộ đếm một lần; còn hai pin khác |
| T03 | Đến trạm khi có hai pin, nhấn E | Chưa thắng; phản hồi nêu cần đủ ba pin; trạng thái pin không đổi |
| T04 | Có ba pin, hành động E hợp lệ tại trạm trùng bước bộ đếm chạm 0 | Thắng theo thứ tự luật đã chốt; không đổi ngay sang thua |
| T05 | Không kích hoạt hợp lệ và để bộ đếm chạm 0 | Thua; không thể nhặt thêm hay bật trạm để sửa kết quả |
| T06 | Tạm dừng, rồi chuyển ứng dụng khác | Đồng hồ không giảm trong trạng thái tạm dừng; trở lại phải có trạng thái rõ trước khi tiếp tục |
| T07 | Chơi lại từ thắng, rồi lặp lại từ thua | Nhân vật, cả ba pin, thời gian và trạm được đặt lại; không còn dữ liệu ván cũ |
| T08 | Không nghe âm thanh, quan sát pin và trạm | Vẫn phân biệt được mục tiêu bằng hình/biểu tượng và thông báo; không phụ thuộc màu hoặc tiếng đơn lẻ |

Đây là ca nghiệp vụ và bàn giao cho một bản nội bộ hẹp. Chúng chưa chứng minh game cân bằng, dễ tiếp cận với mọi nhóm người chơi, tối ưu trên mọi cấu hình hoặc sẵn sàng bán. Nếu cần ngưỡng hiệu năng, nhóm phải chốt thêm cảnh thử, thiết bị, cách đo và điều kiện đạt; không thay bằng một câu “chạy mượt”.

### 6.5. Lỗi ở cổng bàn giao và quyết định không nới tiêu chí

Trong diễn biến giả lập, bản r07 vượt qua phần lớn ca, nhưng T07 phát hiện một pin vẫn mất sau khi chơi lại từ trạng thái thua. Đây là lỗi vi phạm F03/F02, không phải lý do để chuyển “chơi lại sạch” sang ý tưởng tương lai.

Các phép đối chiếu tiếp theo đều quy về cùng khung năng lực 24/20 giờ tính từ lúc chốt ở mục 6.2. Khi công việc đã chạy, dự báo trong khung bằng giờ đã dùng cộng giờ còn phải làm; không giả định nhóm vẫn còn nguyên số giờ ban đầu. Nếu quản lý theo thời gian còn lại tại r07, phải trừ giờ đã dùng khỏi cả năng lực khả dụng lẫn phần việc đã thực hiện để có kết quả tương đương.

Ước lượng sửa và kiểm tra thêm là 1 giờ Lan, 1 giờ Mai. Giữ nguyên tất cả hạng mục sẽ đưa dự báo tổng khung lên 21/17 giờ, chỉ còn 3/3 giờ chưa phân bổ, thấp hơn mức dự phòng 4/4 giờ nhóm đã quyết định giữ.

Tại thời điểm này cả W06 cũ và âm nền CR04 vẫn chưa bắt đầu. W06 đã bị hủy ở quyết định trước, nên **chỉ được thu hồi phần âm nền đang nằm trong kế hoạch**, không được trừ W06 thêm lần nữa.

Nhóm đổi quyết định CR04 thành hoãn âm nền, giữ các tiếng phản hồi thiết yếu đã có trong F04:

```text
Lan: 20 + 1 sửa lỗi - 1 âm nền chưa làm = 20 giờ
Mai: 16 + 1 kiểm tra - 3 âm nền chưa làm = 14 giờ

Dự phòng sau điều chỉnh: Lan 4 giờ; Mai 6 giờ.
```

Quyết định này giữ được mục tiêu thử và chất lượng bắt buộc. Nó cũng minh họa ba điểm:

1. Chi phí sửa lỗi vẫn đi vào dự báo như mọi công việc còn lại.
2. Có thể giảm phần tùy chọn để bảo vệ điều kiện hoàn thành, thay vì tuyên bố lỗi không còn quan trọng.
3. Phần việc đã hủy chỉ được thu hồi một lần; dùng lại số tiết kiệm cũ làm kế hoạch sai dù bảng tính trông hợp lý.

### 6.6. Hồ sơ đóng mốc trong kịch bản minh họa

Bản ghi quyết định cuối của ví dụ:

| Trường | Nội dung đã chốt |
| --- | --- |
| Phạm vi | M1, phiên bản scope-04; giữ F01–F05 |
| Không bàn giao | W06 đã hủy; CR01, CR04 hoãn; CR02 không thuộc M1 |
| Lỗi chặn | Lỗi đặt lại pin được phát hiện ở r07; trong biên bản giả lập đã sửa ở r08 và kiểm tra lại T07 từ cả thắng và thua |
| Bản dùng nghiệm thu lại | r08 trong kịch bản giả lập, không lấy kết quả r07 làm bằng chứng thay thế |
| Kết quả minh họa | T01–T08 đạt trên r08 theo biên bản giả lập của bài |
| Giới hạn | Một màn, một nền tảng, bàn phím, không lưu sau khi thoát, không có mạng |
| Quyết định | M1 đủ điều kiện chuyển cho nhóm thử nội bộ trong kịch bản; chưa có quyết định phát hành thương mại |

Một hồ sơ thật phải đi kèm bản dựng thật, cấu hình kiểm tra, người kiểm tra và dấu vết kết quả có thể đối chiếu. Bảng trên hoàn chỉnh về quyết định trong tình huống học tập, nhưng không thay thế kiểm tra một sản phẩm đang triển khai.

Sau bàn giao, nhóm mở lại danh sách ý tưởng dựa trên kết quả chơi thử. Không tự động bật lại CR01 hay CR04 chỉ vì đã hết mốc. Chúng cần được so với mục tiêu mới và năng lực mới.

## 7. Khóa phạm vi có chọn lọc và xử lý ngày chốt

Đến gần mốc, một nhóm có thể đặt quy ước **ngừng nhận phần bổ sung tùy chọn**. Quy ước đó bảo vệ thời gian tích hợp và nghiệm thu. Nó không có nghĩa ngừng tiếp nhận báo lỗi, không cập nhật hiểu biết hoặc cố giữ một mục tiêu đã mất ý nghĩa.

Một quy ước gọn có thể là:

- Ý tưởng mới được ghi lại nhưng không vào bản đang nghiệm thu nếu chưa có quyết định đổi phạm vi.
- Lỗi vi phạm điều kiện bắt buộc vẫn được đánh giá và xử lý.
- Sửa lỗi phải kèm kiểm tra vùng bị ảnh hưởng, không chỉ chạy lại ca vừa hỏng.
- Nếu không thể đạt mục tiêu với năng lực còn lại, nhóm chọn giảm phạm vi, dời mốc hoặc dừng phép thử; ghi rõ điều gì thay đổi.
- Bất kỳ mô tả bàn giao nào cũng phải cập nhật theo bản thực tế, không tiếp tục dùng lời hứa của kế hoạch cũ.

Khi ngày chốt đến, cần phân biệt ba câu:

1. **Hết khoảng thời gian đã dành:** đây là trạng thái nguồn lực.
2. **Đủ điều kiện bàn giao:** đây là kết luận dựa trên bằng chứng của đúng bản dựng.
3. **Đạt mục tiêu trải nghiệm:** đây là kết luận từ phép thử phù hợp với mục tiêu, có thể cần quan sát người chơi.

Có thể hết thời gian nhưng chưa đủ điều kiện bàn giao. Cũng có thể bản dựng đủ để đưa cho nhóm thử nhưng phép thử cho thấy trải nghiệm chưa đúng ý định. Cả hai là thông tin có giá trị để quyết định tiếp, miễn là không bị đổi tên thành “hoàn thành toàn bộ” cho dễ báo cáo.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả | Điều chỉnh |
| --- | --- | --- |
| Ghi mọi đề nghị vào cột đang làm | Ý tưởng biến thành cam kết mà không ai nhìn chi phí | Tách đề nghị, khảo sát và đã nhận vào mốc |
| Chỉ ước lượng mã chức năng | Thiếu thời gian cho tài nguyên, tích hợp, hồi quy và bản xuất | Ước lượng đầu ra đầu-cuối theo vai trò |
| Cộng quỹ giờ của cả nhóm rồi bỏ qua chuyên môn | Nhìn như còn giờ nhưng người làm phụ thuộc chính đã quá tải | So từng nguồn lực thực, cả người kiêm nhiều việc |
| Dùng hết dự phòng để thêm hiệu ứng | Không còn chỗ xử lý lỗi xuất hiện lúc tích hợp | Bảo vệ dự phòng theo rủi ro đã thống nhất |
| Bỏ ca kiểm tra để gọi tính năng là xong | Chuyển rủi ro sang người nhận mà không nói rõ | Giữ điều kiện bắt buộc; cắt phần tùy chọn hoặc đổi mốc có quyết định |
| Coi danh sách ý tưởng là kế hoạch phiên bản tới | Tạo kỳ vọng mới mà chưa đánh giá lại | Ghi điều kiện xem xét lại, không tự hứa mốc |

## Bài thực hành

### Bài 1. Phân loại theo đường cơ sở

Một bản thử đã chốt: một màn chơi đơn, bàn phím, không lưu sau khi thoát; hướng dẫn hiện chữ và hình phím; chơi lại đặt lại toàn bộ vật phẩm. Hãy phân loại bốn đề nghị sau và nêu việc cần ghi vào hồ sơ:

1. Khi chơi lại, một vật phẩm không xuất hiện lại.
2. Thêm đồng bộ điểm giữa hai máy.
3. Hướng dẫn dùng chữ “phím tương tác” nhưng chưa chốt đó là E hay Space.
4. Tách hàm cập nhật trạng thái thành các phần nhỏ hơn, giữ nguyên luật.

Đầu ra là bảng gồm loại yêu cầu, lý do đối chiếu và một hành động tiếp theo. Nếu một đề nghị chưa rõ chi phí, không tự coi nó là việc miễn phí.

### Bài 2. Kiểm tra một đề nghị đổi phạm vi

Còn 16 giờ lập trình và 12 giờ thiết kế/kiểm tra. Việc đã chọn còn 11 và 8 giờ. Nhóm muốn giữ ít nhất 3 và 2 giờ dự phòng. Một tính năng mới cần 4 và 3 giờ; một lớp trang trí chưa bắt đầu có thể bỏ để thu hồi 2 và 1 giờ.

Hãy tính phần có thể phân bổ thêm trước và sau phép đổi, rồi kết luận có đủ điều kiện nhận thay đổi nếu mục tiêu không bị ảnh hưởng hay không. Nêu hai điều ngoài phép tính vẫn cần xác minh trước khi duyệt.

### Bài 3. Quyết định khi bản dựng chưa đạt

Bản nội bộ của một game đã chốt ba điều kiện: chơi được từ menu đến kết thúc, chơi lại sạch và không cần tiếng để biết đã nhận vật phẩm. Trên bản b12, menu và kết thúc chạy đúng; chơi lại đúng; vật phẩm chỉ phát tiếng, không đổi hình hay bộ đếm hiển thị. Nhóm còn hai giờ, trong đó một giờ đã dành để đóng gói và kiểm tra trên máy khác.

Hãy viết quyết định bàn giao tối đa sáu câu. Quyết định phải nêu điều kiện nào chưa đạt, điều gì không được tuyên bố, một phương án giảm rủi ro và bằng chứng cần có để đổi kết luận. Không mặc định rằng một giờ còn lại chắc chắn đủ sửa.

### Bài 4. Đổi phần đã tích hợp mà không thu hồi nhầm giờ

Mốc M2 của game một màn “Một chuyến thư” cần kiểm chứng người mới tự tìm đường giao thư. Bản dùng bàn phím, chơi đơn và không lưu sau khi thoát. Hoạt ảnh cờ ở menu chỉ là trang trí tùy chọn; bỏ nó không đổi hướng dẫn hoặc phản hồi giao thư. Cờ đã tích hợp một phần nhưng chưa đạt chuẩn hoàn thành.

Từ thời điểm ra quyết định đến ngày chốt, năng lực còn lại của lập trình viên A là 18 giờ và người làm mỹ thuật/kiểm tra B là 14 giờ. Việc đã chọn còn 14/9 giờ theo thứ tự A/B, **đã bao gồm** phần cờ chưa làm 3/4 giờ. Nhóm phải giữ ít nhất 2/3 giờ dự phòng. Hai người trước đó đã dùng 2/1 giờ cho cờ; số giờ đã dùng này không nằm trong năng lực còn lại. Nếu bỏ cờ, phải dành **thêm** 1/1 giờ tháo phần đã tích hợp và kiểm tra hồi quy, chưa có trong bảng việc còn lại.

Một đề nghị mới là bảng kỷ lục lưu trên máy, cần 5/3 giờ đầu-cuối và không cần cho mục tiêu M2. Cùng lúc phát hiện lỗi đặt lại thư khi chơi lại; sửa và kiểm tra lỗi cần thêm 1/1 giờ, chưa nằm trong các ước lượng khác. Các ước lượng trong bài đã giả định không có phụ thuộc bổ sung.

Hãy nộp một phiếu quyết định gồm:

1. Tính phần việc và phần chưa phân bổ nếu vừa bỏ cờ, vừa nhận bảng kỷ lục, vừa sửa lỗi. So với dự phòng theo từng người, không chỉ tổng nhóm.
2. Đề xuất phương án giữ mục tiêu M2, sửa lỗi và bảo vệ dự phòng mà không nhận bảng kỷ lục; tính lại năng lực để kiểm tra.
3. Ghi các mục cần cập nhật trong phiên bản phạm vi mới và ít nhất hai bằng chứng trước khi gọi bản mới đủ điều kiện bàn giao. Giải thích vì sao không được cộng 2/1 giờ đã dùng vào năng lực tương lai.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Vật phẩm không trở lại là lỗi vì vi phạm cam kết chơi lại. Đồng bộ điểm là thay đổi phạm vi, liên quan kết nối và dữ liệu, không được nhận như sửa lỗi của bản không lưu. Chưa chốt phím là việc làm rõ: ghi phím được chọn và cập nhật hướng dẫn/ca kiểm tra, đồng thời xem có ảnh hưởng bố cục hay điều khiển không. Tách hàm là cải thiện nội bộ; phải đánh giá lợi ích và kiểm tra giữ nguyên hành vi, không coi là tính năng mới của người chơi. Tất cả cần ước lượng phần việc còn lại tương ứng.

**Bài 2.** Phần có thể phân bổ thêm ban đầu là `16 - 11 - 3 = 2` giờ lập trình và `12 - 8 - 2 = 2` giờ thiết kế/kiểm tra. Thêm thẳng tính năng 4/3 giờ không đủ. Sau đổi, việc đã chọn thành `11 - 2 + 4 = 13` và `8 - 1 + 3 = 10` giờ. Phần chưa phân bổ là 3/2 giờ, đúng dự phòng tối thiểu; trừ dự phòng thì phần có thể phân bổ thêm sau đổi còn **0/0 giờ**. Vì thế phương án có thể được duyệt về năng lực trong giả định đã cho, nhưng không còn chỗ nhận việc mới ngoài dự phòng. Cần xác minh lớp trang trí thực sự chưa bắt đầu/không có chi phí tháo bỏ và ước lượng mới đã gồm tích hợp, hồi quy cùng các phụ thuộc. Vẫn cần kiểm tra việc bỏ trang trí không phá khả năng đọc tình huống hoặc mục tiêu thử.

**Bài 3.** Chưa đủ điều kiện bàn giao theo đường cơ sở vì việc nhận vật phẩm đang chỉ truyền bằng tiếng. Không gọi b12 là bản đã đạt đầy đủ chỉ vì hai điều kiện còn lại đạt. Giữ một giờ đóng gói/kiểm tra, đánh giá một phản hồi hình hoặc chữ tối thiểu có thể sửa và kiểm tra trong phần năng lực còn lại hay không. Nếu không đủ, hoãn bàn giao hoặc đổi phạm vi/mục tiêu bằng quyết định rõ ràng, không âm thầm xóa điều kiện. Chỉ đổi kết luận sau khi bản mới có phản hồi không phụ thuộc tiếng, kiểm tra hồi quy liên quan đạt và bản xuất được đối chiếu trên máy thử.

**Bài 4.** So sánh trên cùng thời điểm và cùng đơn vị giờ-người:

| Phương án | A: phần việc còn lại | B: phần việc còn lại | Phần chưa phân bổ A/B | So với dự phòng 2/3 giờ |
| --- | ---: | ---: | --- | --- |
| Bỏ cờ, thêm kỷ lục, sửa lỗi | `14 - 3 + 1 + 5 + 1 = 18` | `9 - 4 + 1 + 3 + 1 = 10` | `18 - 18 = 0` / `14 - 10 = 4` | Không đạt: A thiếu 2 giờ dự phòng dù B còn dư |
| Bỏ cờ, hoãn kỷ lục, sửa lỗi | `14 - 3 + 1 + 1 = 13` | `9 - 4 + 1 + 1 = 7` | `18 - 13 = 5` / `14 - 7 = 7` | Đạt về năng lực; phần ngoài dự phòng còn 3/4 giờ |

Chọn phương án thứ hai để bảo vệ mục tiêu tìm đường và sửa lỗi chơi lại. Chỉ thu hồi 3/4 giờ **chưa làm**, vẫn cộng 1/1 giờ tháo bỏ; 2/1 giờ đã dùng là chi phí quá khứ, không thể tạo thêm giờ làm trước ngày chốt. Người có quyền quyết định phải xác nhận phạm vi mới, chẳng hạn `scope-M2-02`, ghi cờ bị bỏ, kỷ lục được hoãn nhưng chưa hứa ngày, lỗi đặt lại là việc bắt buộc và cập nhật bảng việc/ca thử/hướng dẫn theo thay đổi.

Trước khi bàn giao cần bằng chứng trên **cùng bản xuất mới** rằng: chơi lại từ cả thắng và thua khôi phục toàn bộ thư; bỏ cờ không làm hỏng menu, hướng dẫn hoặc vòng giao thư; bản xuất mở được trên máy thử với hồ sơ đúng phiên bản. Phép tính chỉ chứng minh phương án không vượt quỹ giờ theo giả định, không tự chứng minh ca kiểm tra đã đạt hoặc lịch phụ thuộc luôn khả thi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể phân loại một yêu cầu là sửa lỗi hay thêm tính năng chỉ từ tên của yêu cầu?
2. Nếu tổng nhóm còn dư giờ, vì sao một thay đổi vẫn có thể không khả thi?
3. Tiêu chí chấp nhận tính năng, chuẩn hoàn thành chung và điều kiện bàn giao bản dựng trả lời ba câu hỏi khác nhau nào?
4. Khi một bản dựng chưa đạt điều kiện bắt buộc, đến ngày chốt có tự làm điều kiện đó hết hiệu lực không?
5. Đã ghi một ý tưởng vào danh sách hoãn thì có được công bố nó chắc chắn xuất hiện ở phiên bản kế tiếp không? Vì sao?
6. Bản xuất đạt toàn bộ ca bàn giao nội bộ có đủ để kết luận mục tiêu trải nghiệm đã đạt và game sẵn sàng bán không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Phải đối chiếu cam kết đã chốt của đúng mốc. Cùng yêu cầu lưu dữ liệu là sửa lỗi nếu bản hiện tại đã cam kết lưu nhưng lưu sai, còn là thay đổi phạm vi nếu mốc không hứa khả năng đó.
2. Giờ của các chuyên môn không tự thay thế cho nhau và công việc còn có phụ thuộc theo thứ tự. Phải xem năng lực từng người, phần dự phòng, thời điểm bàn giao và chi phí tích hợp; tổng cộng dương có thể che một người quá tải.
3. Tiêu chí chấp nhận hỏi **tính năng thực hiện đúng hành vi nào**; chuẩn hoàn thành chung hỏi **phần việc đã đạt mức chất lượng thống nhất chưa**; điều kiện bàn giao hỏi **bản tổng hợp có đủ phạm vi, khả năng chạy và bằng chứng để trao cho người nhận ở mốc này chưa**. Đóng từng thẻ riêng không thay thế kiểm tra bản xuất tích hợp.
4. Không. Ngày chốt phản ánh giới hạn thời gian, không phải bằng chứng chất lượng. Nhóm phải báo chưa đạt và chọn sửa, cắt phần tùy chọn, dời mốc hoặc đổi mục tiêu bằng quyết định rõ ràng, không xóa điều kiện chỉ để đổi nhãn tiến độ.
5. Không. Danh sách hoãn giữ lại ý tưởng, chưa xác nhận giá trị, năng lực và thứ tự ở mốc tiếp theo. Cần quyết định mới trước khi công bố cam kết; ghi điều kiện xem xét lại thay cho hứa ngày chưa được duyệt.
6. Không. Ca bàn giao chỉ hỗ trợ kết luận trong phạm vi nội bộ đã chọn. Mục tiêu trải nghiệm cần bằng chứng chơi thử phù hợp; phát hành thương mại còn cần chất lượng, quyền sử dụng tài nguyên, hỗ trợ và yêu cầu nền tảng tương ứng. Không suy rộng từ một bộ ca hẹp sang toàn bộ sản phẩm.

</details>

## Checklist nghiệm thu phạm vi và bàn giao

- [ ] Mốc có mục tiêu kiểm chứng, nền tảng, phiên bản đường cơ sở và người quyết định rõ ràng.
- [ ] Phần bao gồm, phần loại trừ và phần tùy chọn không mâu thuẫn giữa hồ sơ với bảng việc.
- [ ] Mỗi yêu cầu mới có phân loại và lý do đối chiếu cam kết, chưa tự biến thành việc đang làm.
- [ ] Ước lượng là phần việc còn lại, cùng đơn vị/khoảng thời gian, đã gồm tích hợp và kiểm tra.
- [ ] Quỹ thời gian của người kiêm nhiều vai trò chỉ được tính một lần và dự phòng được giữ theo người.
- [ ] Hạng mục bị bỏ chỉ thu hồi phần chưa làm; chi phí tháo bỏ và hồi quy được cộng riêng nếu có.
- [ ] Thay đổi được duyệt đã cập nhật đồng thời phạm vi, công việc, ca thử và lời mô tả bàn giao.
- [ ] Tiêu chí tính năng, chuẩn hoàn thành chung và gate bản dựng có bằng chứng riêng, không dùng nhãn “xong mã” thay thế.
- [ ] Ca biên/kết thúc/chơi lại và phản hồi không phụ thuộc một kênh đơn lẻ đã được kiểm tra theo cam kết của mốc.
- [ ] Kết quả nghiệm thu, cấu hình máy thử và hồ sơ phạm vi cùng trỏ về đúng bản xuất sẽ bàn giao.
- [ ] Lỗi chặn chưa đạt không bị che thành hạn chế nhỏ; phần hoãn và giới hạn kết luận được thông báo đúng với quyết định.

## Ghi nhớ

Một cơ chế kiểm soát phạm vi tốt giúp nhóm đổi ý với cái giá được nhìn thấy, không buộc nhóm làm mọi ý tưởng từng được nói ra. Mỗi mốc cần một mục tiêu, một đường cơ sở, phần việc còn lại theo năng lực và bộ bằng chứng hoàn thành. Khi một thay đổi hoặc lỗi xuất hiện, hãy cập nhật cả bốn thay vì chỉ thêm một thẻ vào bảng công việc.

Hoàn thành một mốc có giới hạn là nền tảng để học tiếp. Sự minh bạch về phần chưa làm và điều chưa được kiểm chứng hữu ích hơn một nhãn “xong” che mất cam kết chưa đạt.

## Tài liệu tham khảo

- [Unity Learn: Plan and scope your prototype](https://learn.unity.com/pathway/creative-core/unit/prototyping/tutorial/plan-and-scope-your-prototype-3?version=6.3): tham khảo cách chọn tương tác thiết yếu và phụ thuộc cho một nguyên mẫu đủ hẹp để triển khai.
- [Ken Schwaber và Jeff Sutherland: The 2020 Scrum Guide](https://scrumguides.org/scrum-guide.html): tra các mục Increment và Definition of Done để phân biệt phần việc đang làm với phần đã đạt chuẩn chất lượng chung; biểu mẫu kiểm soát thay đổi trong bài là ví dụ riêng, không phải quy định bổ sung của Scrum.
- [Valve: Steamworks Review Process](https://partner.steamgames.com/doc/store/review_process): đối chiếu yêu cầu kiểm tra bản dựng và tính năng công bố khi chuẩn bị phát hành trên Steam; dùng tài liệu hiện hành của nền tảng cho dự án thực tế.
