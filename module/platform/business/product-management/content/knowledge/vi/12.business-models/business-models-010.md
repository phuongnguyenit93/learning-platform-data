# Kết nối quyết định tính năng với doanh thu, chi phí và rủi ro kinh doanh

> **Trọng tâm bài học:** Kết nối một quyết định tính năng với giá trị người dùng, doanh thu tăng thêm, toàn bộ chi phí bị thay đổi và rủi ro kinh doanh. **Nguyên tắc cốt lõi:** Chỉ so sánh các phương án trên cùng đối chứng, đơn vị và kỳ đánh giá; lợi ích dự kiến không được bù trừ cho việc vi phạm rào chắn bảo vệ người dùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt giá trị người dùng, doanh thu tăng thêm và kết quả sau chi phí bằng một chuỗi nhân quả có thể kiểm chứng.
- Tính kết quả tăng thêm và ngưỡng hòa vốn của các phương án trên cùng kỳ đánh giá, không cộng trùng chuyển đổi hoặc giữ chân.
- Phân loại chi phí xây dựng, vận hành, chi phí đã chi và chi phí cơ hội để chọn khoản liên quan đến quyết định.
- Thiết kế kịch bản độ nhạy, chỉ số rào chắn và thử nghiệm cho giả định có thể làm thay đổi lựa chọn.
- Lập bản quyết định tính năng có đối chứng, người chịu trách nhiệm và điều kiện mở rộng, thu hẹp hoặc dừng.

Một tính năng có thể được người dùng yêu thích nhưng không giúp mô hình kinh doanh bền vững. Ngược lại, một thay đổi làm tăng doanh thu ngắn hạn có thể khiến người dùng mất niềm tin và rời bỏ sản phẩm. Công việc của người quản lý sản phẩm không phải là tối đa hóa một chỉ số đơn lẻ, mà là giải thích được: **tính năng tạo giá trị cho ai, giá trị đó chuyển thành kết quả kinh doanh bằng cách nào, tổ chức phải bỏ ra những gì và điều gì có thể khiến quyết định thất bại**.

Trong bài này, quyết định tính năng được đặt trong toàn bộ hoạt động quản lý sản phẩm: xác định vấn đề, kiểm chứng giả thuyết, định vị, ưu tiên, lập lộ trình, ra mắt và điều chỉnh bằng số liệu. Không cần biến mỗi ý tưởng thành một bảng tính phức tạp. Cần có một lập luận đủ rõ để nhóm biết nên làm gì, kiểm tra điều gì trước và khi nào phải đổi hướng.

## 1. Tách giá trị người dùng khỏi cách doanh nghiệp thu được giá trị

**Giá trị người dùng** là kết quả có ích mà sản phẩm giúp họ đạt được: bớt thao tác, giảm lỗi, hoàn thành công việc nhanh hơn hoặc tự tin hơn khi ra quyết định. **Giá trị doanh nghiệp** là kết quả giúp tổ chức tiếp tục cung cấp giá trị đó: doanh thu, phần đóng góp sau chi phí biến đổi, khả năng giữ khách, chi phí phục vụ thấp hơn hoặc mức rủi ro chấp nhận được.

Hai loại giá trị liên quan nhưng không đồng nhất:

| Đề xuất | Giá trị người dùng có thể có | Cơ chế tạo giá trị doanh nghiệp cần kiểm chứng |
|---|---|---|
| Tự động lập báo cáo | Tiết kiệm thời gian tổng hợp | Tăng chuyển đổi trả phí, giữ khách hoặc bán gói cao hơn |
| Cải thiện tìm kiếm | Tìm đúng nội dung nhanh hơn | Tăng hoàn thành tác vụ, giảm yêu cầu hỗ trợ, tăng giữ chân |
| Hiển thị phí rõ trước thanh toán | Tránh bất ngờ về giá | Có thể giảm bỏ cuộc ở bước cuối, giảm hoàn tiền và bảo vệ niềm tin |
| Cho phép xuất dữ liệu | Dễ cộng tác và chuyển giao công việc | Có thể đáp ứng điều kiện mua của khách tổ chức, dù cũng làm việc rời đi dễ hơn |

Không nên kết luận “tính năng này có giá trị kinh doanh” chỉ vì có nhiều lượt sử dụng. Người dùng có thể dùng vì tính năng được bật mặc định; họ cũng có thể dùng nhiều vì quy trình quá rắc rối. Cần nhìn vào kết quả công việc và hành vi có ý nghĩa.

Một cách viết ngắn gọn:

> Với nhóm người dùng X, vấn đề Y gây ra tổn thất Z. Tính năng A được kỳ vọng cải thiện hành vi B; thay đổi B sẽ tác động đến kết quả kinh doanh C thông qua cơ chế D. Ta sẽ kiểm tra giả định quan trọng nhất bằng E.

Nếu chưa điền được cơ chế D, ý tưởng chưa sẵn sàng để được bảo vệ bằng một con số doanh thu.

## 2. Vẽ chuỗi nhân quả trước khi tính tiền

Một chuỗi lập luận điển hình là:

```mermaid
flowchart TD
    A["Vấn đề của nhóm người dùng mục tiêu"] --> B["Khả năng mới của sản phẩm"]
    B --> C["Kết quả công việc được cải thiện"]
    C --> D["Thay đổi mua, gia hạn hoặc chi phí phục vụ"]
    D --> E["Ước lượng phần tăng thêm so với đối chứng"]
    E --> F["Đối chiếu chi phí toàn vòng đời và kịch bản rủi ro"]
    F --> G{"Đủ bằng chứng và đạt rào chắn?"}
    G -->|Có| H["Mở rộng có giới hạn và tiếp tục đo"]
    G -->|Chưa đủ| I["Thử nghiệm hẹp hoặc dừng phương án"]
    I --> A
    H --> E
```

Sơ đồ tách kết quả công việc khỏi hành vi mua và thêm vòng phản hồi sau quyết định. Nhánh “Chưa đủ” gồm cả thiếu bằng chứng kinh tế lẫn không đạt rào chắn: phải ghi rõ lý do để chọn học tiếp hay dừng, không tự mặc định cứ thử nghiệm là được mở rộng.

Ví dụ với báo cáo định kỳ:

```text
Trưởng nhóm mất nhiều thời gian tổng hợp
    → Có báo cáo định kỳ gửi đúng người
    → Trưởng nhóm hoàn thành báo cáo ít thao tác hơn
    → Một phần tài khoản dùng thử nhận thấy đủ giá trị để trả phí
    → Tăng số tài khoản trả phí so với khi không có tính năng
```

Mỗi mũi tên là một giả thuyết riêng. Báo cáo có thể được tạo thành công nhưng không đúng nội dung người mua cần. Người dùng có thể tiết kiệm thời gian nhưng ngân sách mua phần mềm do một người khác quyết định. Nhóm sản phẩm phải tìm mắt xích yếu nhất, không chỉ đo mắt xích dễ đo nhất.

### 2.1. Luôn có phương án đối chứng

Kết quả tăng thêm được tính so với điều có khả năng xảy ra **nếu không thực hiện phương án đó**, không phải so với số không.

```text
Kết quả tăng thêm = Kết quả khi thực hiện − Kết quả đối chứng
```

Đối chứng có thể là giữ nguyên sản phẩm, sửa lỗi trước, hướng dẫn thủ công, dùng mẫu báo cáo hoặc một cách giải quyết khác. “Không làm tính năng” không có nghĩa doanh nghiệp ngừng phát sinh doanh thu.

Nếu doanh thu tăng sau khi ra mắt, chưa thể quy toàn bộ phần tăng cho tính năng. Cùng lúc đó có thể có mùa cao điểm, chiến dịch tiếp thị, thay đổi giá hoặc thay đổi cơ cấu khách hàng. So sánh trước–sau chỉ là một nguồn tín hiệu; khi khả thi, nhóm nên dùng nhóm đối chứng hoặc thiết kế đo lường giúp tách ảnh hưởng của các yếu tố này.

### 2.2. Gắn chỉ số với từng tầng

| Tầng | Ví dụ chỉ số | Điều chưa thể kết luận chỉ từ chỉ số này |
|---|---|---|
| Tiếp cận | Tỷ lệ tài khoản đủ điều kiện nhìn thấy tính năng | Họ có nhu cầu thực sự |
| Sử dụng | Tỷ lệ thiết lập và chạy báo cáo thành công | Báo cáo giúp hoàn thành công việc |
| Giá trị người dùng | Thời gian hoàn thành tác vụ, tỷ lệ phải sửa báo cáo | Người mua sẽ trả tiền hoặc gia hạn |
| Kinh doanh | Chuyển đổi trả phí, số tháng duy trì trả phí, chi phí phục vụ | Tác động chắc chắn do tính năng gây ra |
| Rào chắn | Khiếu nại, lỗi gửi nhầm, hủy nhận báo cáo, độ tin cậy | Mọi nhóm người dùng đều được hưởng lợi như nhau |

Chỉ số rào chắn là những điều không được phép xấu đi quá mức đã chấp nhận khi tối ưu chỉ số chính. Chẳng hạn, tăng tỷ lệ mua bằng cách làm khó việc hủy gói không phải là thành công bền vững.

## 3. Xác định đúng cơ chế doanh thu

Tính năng thường tác động đến doanh thu qua một hoặc nhiều cơ chế sau:

1. **Thu hút đúng khách hàng:** mở ra một nhóm khách có nhu cầu phù hợp và khả năng mua.
2. **Tăng chuyển đổi:** giúp nhiều tài khoản đủ điều kiện chuyển từ dùng thử hoặc miễn phí sang trả phí.
3. **Giữ doanh thu:** giảm số khách rời đi hoặc kéo dài thời gian họ tiếp tục trả tiền.
4. **Mở rộng:** giúp khách hiện tại mua thêm chỗ ngồi, khối lượng sử dụng hoặc gói cao hơn.
5. **Thay đổi mức thu:** tạo cơ sở cho một cách định giá hoặc đóng gói khác.

Mỗi cơ chế đòi hỏi dữ liệu khác nhau. Một tính năng hỗ trợ cộng tác có thể tốt cho mở rộng số chỗ ngồi nhưng không tác động mạnh đến lượng người đăng ký mới. Không nên bắt mọi tính năng đều chứng minh cùng một loại tăng trưởng.

### 3.1. Dùng đơn vị và mẫu số nhất quán

Với sản phẩm thu phí thuê bao đơn giản:

```text
Doanh thu trong kỳ
    = Tổng số tài khoản-tháng trả phí trong kỳ × Mức thu bình quân mỗi tài khoản-tháng
```

Một tài khoản trả phí trong bốn tháng tương ứng bốn tài khoản-tháng. Đây là cách tránh nhầm giữa “có thêm 100 tài khoản vào cuối kỳ” và “có trung bình thêm 100 tài khoản trong mỗi tháng của kỳ”. Hai giả định tạo doanh thu khác nhau.

Với tính năng tăng chuyển đổi, có thể khởi đầu bằng:

```text
Số tài khoản trả phí tăng thêm
    = Số tài khoản đủ điều kiện × Mức tăng chuyển đổi tuyệt đối
```

Nếu tỷ lệ chuyển đổi tăng từ 4% lên 5%, mức tăng tuyệt đối là **1 điểm phần trăm**, còn mức tăng tương đối là **25%**. Không dùng 25% làm mức tăng tuyệt đối trong phép tính số người mua.

Sau đó phải xét thời điểm bắt đầu trả phí, thời gian duy trì, giảm giá và khả năng thu tiền. Với dự báo dài hơn một kỳ, nên theo dõi từng nhóm khách bắt đầu trả phí cùng thời điểm thay vì giả định mọi khách đều ở lại đến cuối kỳ.

### 3.2. Không cộng trùng nguồn doanh thu

- Nếu một tài khoản vừa chuyển đổi vừa mua gói cao hơn, phải xác định phần doanh thu thuộc từng thay đổi. Không tính toàn bộ giá gói hai lần.
- Nếu người mua chuyển từ gói cũ sang gói mới, chỉ phần chênh lệch so với gói họ vốn sẽ mua mới là doanh thu tăng thêm.
- Nếu một tính năng thay thế dịch vụ trả phí đang bán, phải trừ phần doanh thu bị thay thế.
- Nếu lợi ích giữ chân đã nằm trong dự báo số tài khoản-tháng trả phí, không cộng thêm một khoản “doanh thu giữ chân” giống hệt.

Doanh số giao dịch qua nền tảng, doanh thu của doanh nghiệp và tiền thực thu cũng không phải một khái niệm. Tùy mô hình, cần tính khoản nền tảng thực sự được hưởng, hoàn tiền, ưu đãi và thời điểm thu tiền. Khi chuyển một dự báo sản phẩm thành kế hoạch tài chính chính thức, cần thống nhất cách ghi nhận với bộ phận tài chính.

## 4. Tính chi phí theo toàn bộ vòng đời

Chi phí xây dựng chỉ là một phần của quyết định. Một tính năng nhỏ trên giao diện có thể tạo ra nghĩa vụ vận hành kéo dài nhiều năm.

| Nhóm chi phí | Ví dụ | Câu hỏi cần hỏi |
|---|---|---|
| Khám phá và triển khai ban đầu | Nghiên cứu, thiết kế, lập trình, kiểm thử, chuyển dữ liệu | Bao nhiêu công sức còn phải bỏ ra từ hôm nay? |
| Biến đổi theo sử dụng | Gửi tin, lưu trữ, xử lý báo cáo, phí thanh toán | Ai làm phát sinh chi phí, theo lượt hay theo tài khoản? |
| Vận hành định kỳ | Hỗ trợ, theo dõi chất lượng, xử lý sự cố, nội dung hướng dẫn | Có cần thêm năng lực phục vụ khi mở rộng không? |
| Bảo trì và thay đổi | Nâng cấp phụ thuộc, cập nhật tích hợp, sửa lỗi tương thích | Đội nào tiếp tục sở hữu sau ra mắt? |
| Ra mắt và bán hàng | Đào tạo, tài liệu bán hàng, hỗ trợ chuyển gói | Đã có trong ngân sách nào khác chưa? |
| Ngừng tính năng | Thông báo, xuất dữ liệu, hỗ trợ chuyển đổi | Có thể dừng an toàn không, chi phí là gì? |

### 4.1. Phân biệt chi phí tăng thêm, chi phí đã chi và chi phí cơ hội

**Chi phí tăng thêm** là khoản phát sinh do chọn phương án so với đối chứng. Máy chủ đang phục vụ phần sản phẩm cũ không tự nhiên trở thành toàn bộ chi phí của tính năng mới. Tuy vậy, nếu tính năng buộc tổ chức nâng cấp hạ tầng hoặc tuyển thêm người, phần tăng đó cần được tính.

**Chi phí đã chi** là khoản không thể lấy lại dù chọn phương án nào. Đừng tiếp tục một tính năng kém chỉ vì “đã làm được 80%”. Câu hỏi quyết định là lợi ích còn lại có xứng đáng với chi phí và rủi ro còn lại không. Khoản đã chi vẫn cần được báo cáo để học và quản lý ngân sách, nhưng không nên làm lệch lựa chọn tương lai.

**Chi phí cơ hội** là giá trị của phương án tốt nhất phải bỏ qua khi dùng cùng nguồn lực. Nếu nhóm chọn làm báo cáo, có thể phải lùi việc sửa luồng thanh toán. Không nhất thiết ép mọi chi phí cơ hội thành tiền khi chưa có cơ sở; có thể ghi rõ tác vụ nào bị lùi, thời gian lùi và bằng chứng về ảnh hưởng.

Nếu đã so sánh trực tiếp hai phương án có cùng nguồn lực, đừng tiếp tục trừ lợi ích của phương án kia lần nữa mà không giải thích. Tương tự, không vừa tính đầy đủ lương nhóm trong chi phí xây dựng, vừa cộng lại cùng số giờ đó dưới một nhãn khác.

### 4.2. Từ doanh thu đến phần đóng góp

Trong một mô hình quyết định đơn giản:

```text
Phần đóng góp vận hành tăng thêm
    = Doanh thu tăng thêm − Chi phí vận hành tăng thêm

Kết quả tăng thêm trong kỳ đánh giá
    = Phần đóng góp vận hành tăng thêm − Chi phí đầu tư ban đầu còn phải chi
```

Đây là mô hình phục vụ lựa chọn sản phẩm, không mặc nhiên là lợi nhuận kế toán của toàn doanh nghiệp. Phải ghi rõ khoản nào đã tính, khoản nào chưa tính và thời hạn đánh giá. Nếu có đầu tư lớn hoặc dòng tiền kéo dài nhiều năm, cần cùng bộ phận tài chính xét thời điểm dòng tiền và giá trị theo thời gian thay vì chỉ cộng các năm như nhau.

Điểm hòa vốn của mô hình là mức lợi ích khiến kết quả tăng thêm bằng không. Nó là **ngưỡng kinh tế theo giả định**, không phải bằng chứng rằng thị trường sẽ đạt ngưỡng đó.

## 5. Đặt rủi ro cạnh lợi ích, không giấu ở cuối đề xuất

Rủi ro là điều chưa chắc xảy ra nhưng có thể làm thay đổi kết quả. Nó khác với một chi phí chắc chắn đã biết. Ví dụ, phí gửi mỗi báo cáo là chi phí; việc gửi báo cáo cho sai người là một rủi ro cần phòng ngừa.

| Loại rủi ro | Ví dụ | Cách xử lý trước khi mở rộng |
|---|---|---|
| Nhu cầu và định vị | Tính năng hấp dẫn người dùng nhưng không giải quyết tiêu chí mua | Kiểm tra với đúng nhóm người dùng và người quyết định mua |
| Khả thi và chất lượng | Tạo báo cáo chậm, kết quả không đáng tin | Thử nghiệm kỹ thuật hẹp, quy định mức chất lượng tối thiểu |
| Chi phí và quy mô | Chi phí xử lý tăng nhanh hơn doanh thu | Đo chi phí trên đơn vị, giới hạn sử dụng phù hợp, dự báo tải |
| Quyền riêng tư và truy cập | Báo cáo để lộ dữ liệu ngoài phạm vi được phép | Thiết kế phân quyền, kiểm tra nơi nhận, rà soát chuyên môn |
| Niềm tin và hỗ trợ | Khách hiểu nhầm độ chính xác hoặc lịch gửi | Truyền đạt rõ giới hạn, cho phép kiểm soát và dừng gửi |
| Phụ thuộc và tổ chức | Nhà cung cấp đổi điều kiện, không có đội nhận vận hành | Xác định chủ sở hữu, phương án thay thế và cách ngừng an toàn |

Với mỗi rủi ro trọng yếu, nên ghi:

```text
Sự kiện có thể xảy ra:
Nguyên nhân hoặc điều kiện dẫn tới sự kiện:
Tác động với người dùng và kinh doanh:
Bằng chứng về khả năng xảy ra:
Biện pháp giảm thiểu và chi phí:
Tín hiệu cảnh báo, người theo dõi, hành động khi vượt ngưỡng:
```

Có thể dùng xác suất nhân tổn thất để hỗ trợ phân tích khi có cơ sở ước lượng. Không nên coi tích số đó là quyết định tự động. Một sự cố hiếm nhưng gây tổn hại nghiêm trọng, không thể phục hồi hoặc vi phạm nghĩa vụ không thể được biện minh chỉ bằng doanh thu kỳ vọng cao hơn.

Khi thiếu dữ liệu, dùng mức định tính và nêu rõ sự thiếu chắc chắn tốt hơn là tạo một xác suất chính xác giả. Các rủi ro cũng có thể liên quan nhau: báo cáo sai vừa làm tăng hỗ trợ, vừa tăng hủy gói. Nếu kịch bản doanh thu thấp đã phản ánh việc hủy gói đó, đừng trừ thêm cùng tổn thất lần nữa dưới tên “dự phòng rủi ro”.

## 6. Sản phẩm mẫu: chọn cách giải quyết nhu cầu báo cáo của trưởng nhóm

Các số liệu dưới đây **hoàn toàn giả định để học**, không phải số liệu thị trường hay dự báo cho một doanh nghiệp có thật.

Một sản phẩm quản lý công việc có 1.000 tài khoản trả phí trong phương án giữ nguyên. Trưởng nhóm phản ánh việc tổng hợp báo cáo mất thời gian. Nhóm cân nhắc:

- **Phương án A:** Giữ nguyên trong kỳ này, tiếp tục khám phá vấn đề.
- **Phương án B:** Cung cấp mẫu và quy trình xuất báo cáo đơn giản.
- **Phương án C:** Tự động tạo và gửi báo cáo định kỳ.

### 6.1. Thống nhất khung tính trước

- Kỳ đánh giá là **sáu tháng tính từ lúc quyết định**, không phải sáu tháng sau ra mắt.
- B có một tháng xây dựng, bắt đầu vận hành ở tháng 2; C có hai tháng xây dựng, bắt đầu vận hành ở tháng 3.
- Mức thu bình quân là 300.000 đồng mỗi tài khoản-tháng trả phí, sau các giảm trừ đã giả định trong bài.
- Mỗi tài khoản trả phí tăng thêm làm phát sinh 50.000 đồng chi phí phục vụ nền tảng mỗi tháng, chưa gồm chi phí riêng của tính năng.
- Các tài khoản tăng thêm là **số tài khoản đang trả phí bình quân trong mỗi tháng vận hành so với A**. Đây không phải số đăng ký mới được cộng dồn hằng tháng.
- Số tài khoản tăng thêm đã gộp mọi tác động chuyển đổi và giữ chân trong giả định; không cộng thêm doanh thu giữ chân riêng.
- Có 1.000 tài khoản hiện hữu sử dụng tính năng và làm phát sinh chi phí riêng ở cả B và C. Chi phí nền tảng cũ của họ không đổi nên không đưa vào phần tăng thêm.
- Giả sử chưa có tác động thay thế doanh thu và số dư giá trị sau tháng 6 không được tính. Hai giả định này cần được xem lại nếu dùng mô hình để ra quyết định thật.
- Chi phí xây dựng trong bảng là toàn bộ khoản tăng thêm còn phải chi cho phương án. Chi phí vận hành cố định và chi phí theo tài khoản không trùng nhau.

| Đầu vào | B: mẫu báo cáo | C: báo cáo tự động |
|---|---:|---:|
| Số tháng vận hành trong kỳ | 5 | 4 |
| Tài khoản trả phí tăng thêm bình quân mỗi tháng vận hành | 60 | 120 |
| Chi phí xây dựng một lần | 20 triệu đồng | 60 triệu đồng |
| Chi phí riêng của tính năng mỗi tài khoản-tháng sử dụng | 2.000 đồng | 12.000 đồng |
| Chi phí vận hành cố định tăng thêm mỗi tháng vận hành | 2 triệu đồng | 6 triệu đồng |

Để giữ bài toán rõ ràng, giả sử mọi tài khoản tăng thêm đều sử dụng tính năng, các mức chi phí trong bảng không đổi trong kỳ và nhóm đã đưa chi phí ra mắt cần thiết vào các khoản tương ứng. Thực tế phải thay các giả định này bằng dữ liệu sử dụng, báo giá và kế hoạch nhân lực phù hợp.

### 6.2. Tính phương án B

Đơn vị trong phép tính sau là **triệu đồng**, trừ số tài khoản và số tháng:

```text
Doanh thu tăng thêm
    = 60 × 0,300 × 5 = 90

Chi phí nền tảng cho tài khoản tăng thêm
    = 60 × 0,050 × 5 = 15

Chi phí riêng của tính năng cho cả tài khoản cũ và tăng thêm
    = (1.000 + 60) × 0,002 × 5 = 10,6

Chi phí vận hành cố định tăng thêm
    = 2 × 5 = 10

Kết quả tăng thêm trong kỳ
    = 90 − 15 − 10,6 − 10 − 20 = 34,4
```

Theo giả định cơ sở, B tạo kết quả tăng thêm dương **34,4 triệu đồng** trong sáu tháng.

### 6.3. Tính phương án C

```text
Doanh thu tăng thêm
    = 120 × 0,300 × 4 = 144

Chi phí nền tảng cho tài khoản tăng thêm
    = 120 × 0,050 × 4 = 24

Chi phí riêng của tính năng cho cả tài khoản cũ và tăng thêm
    = (1.000 + 120) × 0,012 × 4 = 53,76

Chi phí vận hành cố định tăng thêm
    = 6 × 4 = 24

Kết quả tăng thêm trong kỳ
    = 144 − 24 − 53,76 − 24 − 60 = −17,76
```

C có doanh thu tăng thêm cao hơn nhưng kết quả trong kỳ thấp hơn B. Nguyên nhân không chỉ là chi phí xây dựng: tính năng phát sinh chi phí sử dụng cho cả khách cũ và có ít tháng tạo doanh thu hơn trong cùng kỳ đánh giá.

Sai lầm dễ gặp là chỉ tính 12.000 đồng cho 120 tài khoản tăng thêm và bỏ qua chi phí phục vụ 1.000 tài khoản hiện hữu. Sai lầm ngược lại là tính lại toàn bộ chi phí nền tảng cũ không thay đổi của 1.000 tài khoản đó như một khoản do tính năng mới gây ra.

### 6.4. Tìm ngưỡng hòa vốn

Gọi `n` là số tài khoản trả phí tăng thêm bình quân trong mỗi tháng vận hành. Giữ nguyên các giả định khác:

```text
B: Kết quả = n × (0,300 − 0,050 − 0,002) × 5
               − 1.000 × 0,002 × 5 − 2 × 5 − 20
           = 1,24n − 40                 (triệu đồng)

C: Kết quả = n × (0,300 − 0,050 − 0,012) × 4
               − 1.000 × 0,012 × 4 − 6 × 4 − 60
           = 0,952n − 132               (triệu đồng)
```

- B hòa vốn ở khoảng **32,26 tài khoản tăng thêm bình quân**; nếu lập kế hoạch bằng số nguyên, cần ít nhất 33.
- C hòa vốn ở khoảng **138,66 tài khoản tăng thêm bình quân**; nếu lập kế hoạch bằng số nguyên, cần ít nhất 139.

Các ngưỡng này không bao gồm phần đệm cho sai số hay các chi phí ngoài phạm vi đã nêu. Nếu phần đóng góp trên mỗi đơn vị tăng thêm bằng không hoặc âm, tăng số người dùng không tạo được điểm hòa vốn theo công thức hiện tại; phải thay đổi mức thu, chi phí hoặc cách cung cấp giá trị.

### 6.5. Dùng kịch bản thay cho một dự báo duy nhất

| Phương án | Giả định thấp | Kết quả thấp | Giả định cơ sở | Kết quả cơ sở | Giả định cao | Kết quả cao |
|---|---:|---:|---:|---:|---:|---:|
| B | `n = 30` | −2,8 triệu | `n = 60` | 34,4 triệu | `n = 90` | 71,6 triệu |
| C | `n = 70` | −65,36 triệu | `n = 120` | −17,76 triệu | `n = 200` | 58,4 triệu |

Đây là các kịch bản độ nhạy theo số tài khoản, chưa phải phân phối xác suất. Không lấy trung bình ba cột rồi gọi đó là giá trị kỳ vọng nếu chưa có căn cứ gán xác suất. Cũng cần kiểm tra riêng thời gian chậm ra mắt, tần suất dùng và chi phí trên mỗi báo cáo nếu chúng có thể thay đổi mạnh.

Kết luận hợp lý ở thời điểm này là **B đáng được kiểm chứng trước**, không phải “B chắc chắn tốt” hoặc “C không bao giờ nên làm”. C có thể đáng làm trong kỳ dài hơn hoặc với bằng chứng nhu cầu mạnh hơn. Tuy nhiên, kéo dài kỳ đánh giá chỉ để làm con số đẹp hơn là không hợp lý; phải có cơ sở cho khả năng giữ khách, chi phí bảo trì và lợi ích dài hạn.

### 6.6. Sản phẩm đầu ra: bản quyết định và bảng quy tắc xem lại

Đây là bản quyết định đã điền cho đúng dữ kiện giả định ở trên, không phải một mẫu để trống. **Quyết định hiện tại là kiểm chứng B trước**, chưa phải phê duyệt xây C hoặc cam kết B sẽ tạo 34,4 triệu đồng thực tế.

| Thành phần | Nội dung quyết định |
|---|---|
| Vấn đề và người hưởng lợi | Trưởng nhóm mất thời gian tổng hợp báo cáo; cần kiểm tra tác vụ thực tế và xác định người phê duyệt mua của tài khoản. |
| Đối chứng và phương án | A giữ nguyên; B dùng mẫu và quy trình xuất; C tự động tạo và gửi. So sánh trên sáu tháng từ lúc quyết định. |
| Cơ chế tạo giá trị | B giảm công tổng hợp; giả thuyết là giá trị đó làm tăng tài khoản-tháng trả phí so với A, không phải chỉ tăng lượt xuất. |
| Kết quả kinh tế cơ sở | B: doanh thu 90 triệu, tổng chi phí tăng thêm 55,6 triệu, kết quả 34,4 triệu. C: doanh thu 144 triệu, tổng chi phí tăng thêm 161,76 triệu, kết quả −17,76 triệu. Tất cả là đầu vào và kết quả mô hình, chưa phải quan sát. |
| Lựa chọn trước mắt | Thiết kế thí điểm B ở các tài khoản đúng nhu cầu, chỉ cho người có quyền xuất dữ liệu; chưa mở rộng C. A vẫn là lựa chọn nếu chưa thể thí điểm an toàn. |
| Bằng chứng cần thu | Quan sát thời gian và lỗi khi làm cùng tác vụ; đo hành vi trả phí theo tài khoản so với đối chứng; ghi chi phí riêng, hỗ trợ và người nhận dữ liệu. |
| Giới hạn diễn giải | Ngưỡng B khoảng 32,26 tài khoản tăng thêm bình quân chỉ đúng khi giữ nguyên chi phí và thời gian. Không dùng ngưỡng 33 làm số người cần tuyển cho thử nghiệm. |
| Trách nhiệm | PM sở hữu quyết định và giả định; nhóm dữ liệu thiết kế so sánh; tài chính kiểm tra đơn vị, khoản tính và thời điểm thu; kỹ thuật cùng người phụ trách dữ liệu xác minh phân quyền; hỗ trợ ghi nhận công phục vụ. Đây là vai trò được đề xuất trong ca học tập. |
| Điểm xem lại | Xem ngay khi có sự cố quyền truy cập; đánh giá kinh tế sau chu kỳ thanh toán đầy đủ đầu tiên và khi đủ thời gian, mẫu theo thiết kế đo lường. Nếu chưa đủ, báo chưa kết luận, không suy ra giữ chân dài hạn. |

Trong bản minh họa, điều kiện kinh tế tối thiểu để đề nghị mở rộng B là kết quả tăng thêm không âm trong kỳ sáu tháng ở kịch bản thận trọng có bằng chứng hỗ trợ; đây chưa phải điều kiện đủ để ra mắt. Bảng quy tắc dưới đây được áp dụng **từ trên xuống**, quy tắc đầu tiên thỏa điều kiện quyết định hành động. Nhờ vậy, kết quả tài chính dương không vô tình ghi đè điều kiện an toàn.

| Ưu tiên | Điều kiện quan sát hoặc bằng chứng | Hành động và đầu ra cần ghi |
|---|---|---|
| 1 | Có dữ liệu bị xuất hoặc gửi ngoài quyền, hoặc chưa xác minh được kiểm soát truy cập | Dừng luồng bị ảnh hưởng, kiểm soát phạm vi và xử lý nguyên nhân; chỉ xem xét mở lại sau khi xác minh biện pháp và được vai trò chịu trách nhiệm chấp thuận. |
| 2 | Không có sự cố quyền truy cập nhưng chưa có bằng chứng đủ tin cậy về cải thiện tác vụ hoặc phần trả phí tăng thêm | Giữ phạm vi học tập có kiểm soát hoặc dừng nếu không đáng học tiếp; ghi giả định còn thiếu, không duyệt mở rộng chỉ dựa vào lượt dùng. |
| 3 | Có bằng chứng về giá trị và tác động tăng thêm; mô hình cập nhật của B có kết quả tăng thêm không âm trong kỳ sáu tháng ở kịch bản thận trọng có cơ sở; vận hành đáp ứng rào chắn | Đề nghị mở rộng B theo đợt trong nguồn lực được phê duyệt, tiếp tục theo dõi chi phí và rào chắn; ghi phiên bản mô hình và người phê duyệt. |
| 4 | Đã đủ bằng chứng đánh giá nhưng mô hình B cập nhật không đạt yêu cầu kinh tế hoặc vận hành | Thu hẹp, đổi cách cung cấp hoặc trở về A. Chỉ mở một quyết định kiểm chứng C riêng nếu bằng chứng và mô hình so sánh mới ủng hộ, không tự động chuyển sang C. |

**Vì sao thiết kế bản quyết định theo cách này?**

1. **Cùng mốc thời gian:** Giữ độ trễ ra mắt trong sáu tháng để C không được hưởng thêm thời gian tạo lợi ích một cách ngầm định.
2. **Đúng đối tượng phát sinh chi phí:** Tính phí riêng cho 1.000 khách cũ và khách tăng thêm, nhưng chỉ tính chi phí nền tảng tăng thêm của khách mới; nhờ đó không bỏ sót cũng không gán lại chi phí cũ không đổi.
3. **Tách dự báo khỏi bằng chứng:** B có kết quả cơ sở tốt hơn nên được kiểm chứng trước, chứ chưa được xem là thành công; đo tác vụ và hành vi mua giúp kiểm tra từng mắt xích.
4. **Ưu tiên rào chắn và khả năng sửa sai:** Quy tắc quyền truy cập đứng trước kinh tế; mở rộng theo đợt tạo cơ hội dừng mà không tiếp tục tăng phạm vi ảnh hưởng.

**Nhánh biên:** Nếu B đạt 40 tài khoản tăng thêm bình quân thì kết quả mô hình là 9,6 triệu đồng, nhưng đồng thời xuất dữ liệu sai quyền, quy tắc 1 vẫn áp dụng. Nếu không có sự cố nhưng ra mắt B chậm thêm một tháng, chỉ còn bốn tháng vận hành: với n = 60, kết quả là `60 × 0,248 × 4 − 1.000 × 0,002 × 4 − 2 × 4 − 20 = 23,52 triệu đồng`; phải cập nhật ngưỡng hòa vốn thành `36 / 0,992 ≈ 36,29`, không giữ nguyên ngưỡng cũ. Hai tình huống biên này độc lập, không cộng dồn.

## 7. Chọn thử nghiệm giúp giảm rủi ro quyết định

Thử nghiệm tốt không chỉ hỏi người dùng có thích tính năng hay không. Nó phải làm giảm sự thiếu chắc chắn có thể thay đổi lựa chọn giữa A, B và C.

### 7.1. Xác định giả định quyết định

Trong tình huống trên, những câu hỏi có giá trị gồm:

- Trưởng nhóm có thực sự cần báo cáo đều đặn hay chỉ cần xuất dữ liệu vào một vài thời điểm?
- Mẫu đơn giản có giải quyết đủ vấn đề để khách mua hoặc tiếp tục trả phí không?
- Ai quyết định mua và điều kiện mua có bao gồm quyền truy cập, định dạng hoặc độ chính xác nào?
- Có bao nhiêu tài khoản sẽ dùng, với tần suất nào và chi phí thực tế trên mỗi tài khoản-tháng là bao nhiêu?
- Một người dùng tiết kiệm thời gian có tạo được thay đổi mua hàng đủ lớn hay không?

Nếu vấn đề lớn nhất là khả năng người mua trả tiền, việc tối ưu tốc độ tạo báo cáo chưa phải thử nghiệm quan trọng nhất.

### 7.2. Ghép phương pháp với câu hỏi

| Câu hỏi | Cách kiểm tra có thể dùng | Giới hạn cần nhớ |
|---|---|---|
| Vấn đề có đáng giải quyết? | Quan sát quy trình thật, phỏng vấn theo tác vụ gần nhất | Lời kể không tự chứng minh tác động doanh thu |
| Giải pháp có dùng được? | Nguyên mẫu và kiểm tra hoàn thành tác vụ | Dùng được không đồng nghĩa sẽ trả tiền |
| Mẫu báo cáo có tạo đủ giá trị? | Thí điểm hẹp, có thể hỗ trợ thủ công và công khai cách cung cấp | Công sức thủ công không phản ánh chi phí khi tự động hóa ở quy mô lớn |
| Có tác động tăng thêm? | Thử nghiệm có nhóm đối chứng ở cấp tài khoản khi khả thi | Cần đủ thời gian, cỡ mẫu và tránh tác động chéo giữa các nhóm |
| Chi phí có kiểm soát được? | Đo lượt chạy, chi phí, lỗi và tải trong thí điểm có giới hạn | Mẫu nhỏ có thể chưa bộc lộ các trường hợp dùng rất nặng |

Không giả vờ đã có sản phẩm hoàn chỉnh hoặc đánh lừa khách về khả năng cung cấp để đo nhu cầu. Các cam kết bán hàng và điều kiện dùng thử phải đúng với những gì tổ chức thực sự có thể đáp ứng.

### 7.3. Đặt điều kiện quyết định trước khi xem kết quả

Ví dụ điều kiện cho B:

- Chứng minh người dùng mục tiêu hoàn thành báo cáo tốt hơn bằng quan sát tác vụ, không chỉ bằng số lượt bấm.
- Có dữ liệu đủ tin cậy để cập nhật dự báo tài khoản-tháng trả phí tăng thêm và so với ngưỡng kinh tế của B.
- Không mở rộng nếu phát hiện gửi hoặc hiển thị dữ liệu ngoài quyền truy cập; xử lý nguyên nhân trước.
- Ghi nhận chi phí hỗ trợ và chi phí sử dụng thực tế, không chỉ doanh thu.
- Khi bằng chứng về nhu cầu yếu hoặc mô hình mới cho kết quả không chấp nhận được, thu hẹp, thay cách giải quyết hoặc dừng.

Mức 33 tài khoản trong mô hình B là ngưỡng hòa vốn làm tròn, **không phải** cỡ mẫu thử nghiệm và **không phải** tiêu chuẩn ý nghĩa thống kê. Cỡ mẫu, thời gian quan sát và mức độ chắc chắn cần thiết phụ thuộc dữ liệu nền, mức thay đổi cần phát hiện và hậu quả của quyết định sai. Không tuyên bố tăng giữ chân dài hạn sau một thí điểm chỉ kéo dài vài ngày.

## 8. Đưa kết quả vào ưu tiên và lộ trình

Để tránh cuộc họp chỉ xoay quanh “tính năng nào có vẻ nhiều tiền hơn”, có thể ra quyết định theo bốn tầng:

1. **Điều kiện bắt buộc:** an toàn dữ liệu, nghĩa vụ, chất lượng tối thiểu, khả năng hỗ trợ. Không dùng điểm doanh thu để bù cho việc không đáp ứng điều kiện bắt buộc.
2. **Phù hợp vấn đề và chiến lược:** đúng khách hàng mục tiêu, phù hợp định vị và năng lực sản phẩm muốn xây dựng.
3. **Hiệu quả kinh tế:** lợi ích tăng thêm so với chi phí, giới hạn tiền và nguồn lực, độ nhạy của kết quả.
4. **Mức độ chắc chắn và khả năng đảo ngược:** bằng chứng mạnh đến đâu, học tiếp mất bao lâu, có thể thu hẹp hoặc dừng mà không gây hại không.

Điểm số ưu tiên có thể tóm tắt thảo luận nhưng không thay thế lập luận. Hai ý tưởng cùng điểm có thể khác hẳn về thời gian hoàn vốn, tổn thất khi sai và khả năng tiếp cận khách hàng.

Một lộ trình phù hợp cho tình huống minh họa có thể là:

```text
Xác minh tác vụ và người mua
    → Thí điểm mẫu báo cáo với nhóm đủ điều kiện
    → Đo giá trị, tác động mua hàng và chi phí
    → Quyết định mở rộng B, thử C có giới hạn hoặc dừng
```

Ở mỗi chặng, ghi rõ điều kiện để đi tiếp thay vì mặc định đã bắt đầu thì phải hoàn thành toàn bộ lộ trình. Việc chưa xây C ngay là một lựa chọn quản lý nguồn lực và học hỏi, không phải kết luận phủ nhận nhu cầu tự động hóa.

## 9. Lập bản quyết định ngắn nhưng kiểm tra được

Một bản quyết định có thể dùng cấu trúc sau:

```text
Vấn đề và khách hàng:
    Ai đang gặp vấn đề, mức ảnh hưởng, bằng chứng hiện có.

Phương án và đối chứng:
    Giữ nguyên, giải pháp nhỏ hơn, giải pháp đầy đủ; phạm vi từng phương án.

Chuỗi tạo giá trị:
    Khả năng mới → kết quả người dùng → hành vi mua/giữ chân/chi phí.

Khung kinh tế:
    Kỳ đánh giá, đơn vị, đối chứng, thời điểm ra mắt,
    doanh thu tăng thêm, chi phí một lần và định kỳ, khoản chưa tính.

Giả định quan trọng:
    Giá trị thấp/cơ sở/cao, nguồn bằng chứng và người chịu trách nhiệm kiểm tra.

Rủi ro và rào chắn:
    Sự kiện, tác động, phòng ngừa, tín hiệu cảnh báo, cách dừng an toàn.

Quyết định hiện tại:
    Làm gì trước, giới hạn nguồn lực, lý do chọn và lý do chưa chọn phương án khác.

Đo lường và xem lại:
    Chỉ số chính, chỉ số rào chắn, thiết kế so sánh,
    thời điểm xem lại, người quyết định, điều kiện mở rộng/đổi hướng/dừng.
```

Với mỗi số liệu, nên phân biệt ba trạng thái: **đã quan sát**, **ước lượng từ bằng chứng** và **giả định chưa kiểm chứng**. Một con số có nhiều chữ số thập phân không làm nó đáng tin hơn. Lưu lại nguồn và ngày của bằng chứng để lần xem lại biết điều gì đã thay đổi.

Sau ra mắt, cập nhật theo cùng đơn vị và kỳ quan sát. Nếu chênh lệch với dự báo, tách nguyên nhân: ít tài khoản đủ điều kiện hơn, ít người dùng hơn, tác động chuyển đổi thấp hơn, ra mắt chậm hơn hay chi phí cao hơn. Nhờ đó, nhóm biết nên cải thiện khám phá, cách cung cấp giá trị, cách đóng gói hay vận hành, thay vì chỉ kết luận “tính năng thất bại”.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Lấy số lượt dùng làm doanh thu | Bỏ qua sự sẵn sàng trả tiền và đối chứng | Viết rõ chuỗi nhân quả và đo hành vi mua phù hợp |
| Tính toàn bộ doanh thu gói mới là tăng thêm | Bỏ qua doanh thu vốn đã có và phần bị thay thế | Chỉ tính chênh lệch so với đối chứng |
| Bỏ chi phí của khách cũ được dùng tính năng mới | Đánh giá thấp chi phí mở rộng | Tách người làm phát sinh chi phí khỏi người mang lại doanh thu mới |
| Chỉ tính chi phí xây dựng | Che khuất hỗ trợ, vận hành và bảo trì | Ước lượng toàn vòng đời trong kỳ đã chọn |
| So hai phương án với hai kỳ khác nhau | Ưu ái phương án được tính nhiều tháng tạo lợi ích hơn | Dùng cùng mốc quyết định và thể hiện độ trễ ra mắt |
| Đếm trùng chuyển đổi, giữ chân hoặc rủi ro | Phóng đại lợi ích hoặc tổn thất | Đối chiếu theo tài khoản-tháng và cơ chế tác động |
| Xem giả định cơ sở là lời hứa | Che giấu độ thiếu chắc chắn | Dùng kịch bản và kiểm tra biến có thể đảo chiều quyết định |
| Dùng doanh thu để biện minh cho tổn hại người dùng | Làm suy yếu niềm tin và tính bền vững | Đặt điều kiện bắt buộc và rào chắn trước khi tối ưu |
| Tiếp tục chỉ vì đã chi nhiều | Giữ nguồn lực trong phương án không còn hợp lý | So lợi ích và chi phí còn lại, kể cả cách dừng |

## Bài thực hành

Dùng đúng khung sáu tháng và dữ kiện của tình huống ở mục 6. Các câu dưới đây là **độc lập**, không cộng dồn thay đổi giữa các câu.

1. Nhóm cho rằng C có 144 triệu đồng doanh thu tăng thêm, lớn hơn 90 triệu đồng của B, nên C phải được ưu tiên. Hãy chỉ ra ít nhất ba phần còn thiếu trong kết luận này.
2. Trong B, giả sử số tài khoản trả phí tăng thêm bình quân chỉ đạt 40 mỗi tháng vận hành. Giữ nguyên mọi đầu vào khác. Tính kết quả tăng thêm của B và cho biết kết quả đó có đủ chứng minh nên mở rộng hay không.
3. Trong C, giả sử chi phí riêng của tính năng giảm từ 12.000 xuống 6.000 đồng trên mỗi tài khoản-tháng sử dụng. Số tài khoản tăng thêm vẫn là 120, các đầu vào còn lại không đổi. Tính kết quả mới. Việc giảm một nửa chi phí này có làm tổng chi phí của C giảm một nửa không?
4. Viết một giả thuyết giá trị người dùng, một giả thuyết kinh doanh và hai chỉ số rào chắn cho tính năng báo cáo. Nêu cách kiểm tra mà không mặc định người dùng nói thích là sẽ mua.
5. Nêu một trường hợp nên trì hoãn mở rộng dù kết quả kinh tế dự kiến dương và một bằng chứng cần có trước khi xem xét mở rộng lại.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** Cần xem chi phí xây dựng, chi phí vận hành và chi phí sử dụng của cả khách cũ lẫn khách tăng thêm; độ trễ ra mắt; độ tin cậy của giả định; rủi ro; nguồn lực bị chiếm dụng. B và C cũng có thể đáp ứng mức nhu cầu khác nhau. Doanh thu cao hơn không tự chứng minh hiệu quả kinh tế hoặc sự phù hợp tốt hơn.

**Bài 2:** Dùng công thức `1,24n − 40`, kết quả là `1,24 × 40 − 40 = 9,6 triệu đồng`. Đây là kết quả dương theo mô hình, nhưng vẫn phải kiểm tra bằng chứng về tác động tăng thêm, chi phí chưa tính, độ nhạy và rào chắn. Không thể chỉ từ một giá trị dự báo dương mà khẳng định mở rộng là đúng.

**Bài 3:** Chi phí riêng mới là `1.120 × 0,006 × 4 = 26,88 triệu đồng`. Kết quả mới của C là `144 − 24 − 26,88 − 24 − 60 = 9,12 triệu đồng`. Tổng chi phí trong kỳ giảm từ `161,76` xuống `134,88 triệu đồng`, không giảm một nửa, vì các khoản nền tảng, vận hành cố định và xây dựng không đổi. Phải có cơ sở thực tế cho việc giảm đơn giá, không chỉ thay số trong bảng.

**Bài 4:** Một câu trả lời có thể là: mẫu báo cáo giúp trưởng nhóm hoàn thành cùng tác vụ với ít thời gian và ít chỉnh sửa hơn; sự cải thiện đó làm tăng số tài khoản-tháng trả phí so với đối chứng. Đo tác vụ bằng thử nghiệm sử dụng, sau đó đo hành vi mua trong thí điểm phù hợp. Rào chắn có thể gồm lỗi hiển thị dữ liệu ngoài quyền và tỷ lệ khiếu nại về báo cáo. Ngưỡng cụ thể phải dựa vào mức độ tác hại và khả năng phục vụ, không chọn tùy tiện.

**Bài 5:** Ví dụ phát hiện báo cáo gửi đến người không có quyền xem. Cần dừng phần bị ảnh hưởng, xử lý nguyên nhân và xác minh kiểm soát truy cập trước khi xem xét mở rộng. Doanh thu dự kiến dương không bù được việc tiếp tục để lộ dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao tính năng được dùng nhiều chưa chứng minh được nó tạo giá trị kinh doanh?
2. Phần đóng góp vận hành tăng thêm khác kết quả tăng thêm trong kỳ ở khoản nào?
3. Phân biệt điểm phần trăm với phần trăm tương đối khi tỷ lệ chuyển đổi tăng từ 4% lên 5%. Vì sao điều này ảnh hưởng dự báo?
4. Chi phí đã chi và chi phí cơ hội có vai trò khác nhau thế nào trong lựa chọn tiếp theo?
5. Vì sao xác suất rủi ro nhân tổn thất không đủ để tự động quyết định ra mắt?
6. Khi nào ngưỡng hòa vốn tính theo số tài khoản không tồn tại trong mô hình tuyến tính đang dùng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lượt dùng chỉ chứng minh hành vi sử dụng, có thể do mặc định hoặc quy trình rắc rối. Cần chứng minh tác vụ được cải thiện và liên hệ với mua, gia hạn hoặc chi phí so với đối chứng, vì đó mới là cơ chế tạo kết quả kinh doanh tăng thêm.
2. Kết quả tăng thêm trong kỳ còn trừ chi phí đầu tư ban đầu còn phải chi. Phần đóng góp vận hành chỉ lấy doanh thu tăng thêm trừ chi phí vận hành tăng thêm, nên có thể dương trong khi chưa thu hồi được đầu tư.
3. Tăng từ 4% lên 5% là 1 điểm phần trăm tuyệt đối và 25% tương đối. Tính số tài khoản mua tăng thêm bằng số đủ điều kiện nhân 0,01, không nhân 0,25, vì dùng nhầm sẽ phóng đại số người mua.
4. Chi phí đã chi không thay đổi dù chọn gì nên không biện minh cho việc tiếp tục. Chi phí cơ hội là giá trị của lựa chọn tốt nhất bị bỏ qua nên vẫn liên quan; nếu đã so sánh trực tiếp các phương án thì không trừ lợi ích phương án kia lần thứ hai.
5. Phép nhân phụ thuộc ước lượng có thể thiếu tin cậy và không phản ánh đầy đủ tổn hại nghiêm trọng, nghĩa vụ hay khả năng khôi phục. Do đó cần điều kiện bắt buộc, biện pháp giảm thiểu và quyền dừng, không dùng doanh thu kỳ vọng để hợp thức hóa việc không đạt rào chắn.
6. Khi phần đóng góp trên mỗi tài khoản tăng thêm bằng không hoặc âm và vẫn còn khoản chi phí cố định dương cần bù, tăng số tài khoản không giúp hòa vốn. Phải đổi mức thu, chi phí hoặc cách cung cấp; không cố chia cho số không hoặc coi ngưỡng âm là mục tiêu kinh doanh.

</details>

## Checklist nghiệm thu

- [ ] Nêu đúng nhóm người dùng, tác vụ, người quyết định mua và bằng chứng cho vấn đề cần giải quyết.
- [ ] Viết được chuỗi khả năng sản phẩm → kết quả công việc → hành vi kinh doanh, kèm giả định cần kiểm tra ở từng mắt xích.
- [ ] Xác định phương án đối chứng và tính phần tăng thêm, không coi toàn bộ doanh thu hiện hữu là tác động của tính năng.
- [ ] Dùng cùng mốc quyết định, kỳ đánh giá và đơn vị tài khoản-tháng cho mọi phương án; tính cả độ trễ ra mắt.
- [ ] Liệt kê chi phí còn phải chi theo vòng đời; phân biệt người phát sinh chi phí với người tạo doanh thu mới và không tính trùng công sức.
- [ ] Kiểm tra doanh thu chuyển đổi, giữ chân, mở rộng và thay thế không chồng lặp trong cùng tài khoản-tháng.
- [ ] Tính lại ngưỡng hòa vốn từ đúng phần đóng góp đơn vị; nêu cách xử lý khi phần đóng góp bằng không hoặc âm.
- [ ] Có kịch bản thấp, cơ sở, cao và kiểm tra ít nhất một biến ngoài lượng khách, chẳng hạn chậm ra mắt hoặc phí sử dụng.
- [ ] Đặt điều kiện dừng khi sai quyền dữ liệu; ghi người xử lý và bằng chứng cần có trước khi mở lại.
- [ ] Ghép thử nghiệm với giả định quyết định; không nhầm ngưỡng kinh tế với cỡ mẫu hoặc lời nói thích với hành vi trả phí.
- [ ] Gắn nhãn số liệu đã quan sát, ước lượng hoặc giả định; lưu nguồn, ngày và khoản chưa tính để người khác kiểm tra được.
- [ ] Ghi lựa chọn hiện tại, chủ sở hữu, điểm xem lại và điều kiện mở rộng, thu hẹp hoặc dừng theo mô hình được cập nhật.

## Ghi nhớ để áp dụng

- Bắt đầu từ vấn đề người dùng, rồi giải thích cơ chế tạo giá trị kinh doanh.
- Luôn tính **phần tăng thêm so với đối chứng**, cùng đơn vị và cùng kỳ đánh giá.
- Theo dõi toàn bộ chi phí bị quyết định làm thay đổi, kể cả chi phí phục vụ khách hiện hữu và nghĩa vụ sau ra mắt.
- Dùng điểm hòa vốn để biết cần chứng minh điều gì; dùng kịch bản để biết giả định nào có thể đảo chiều lựa chọn.
- Đặt rào chắn cho rủi ro nghiêm trọng trước khi tối ưu doanh thu.
- Ưu tiên không chỉ là chọn tính năng để xây, mà còn là chọn bằng chứng cần thu thập và điều kiện để dừng.

Một quyết định sản phẩm tốt không cần dự báo đúng tuyệt đối. Nó cần minh bạch về giả định, có lý do kinh tế rõ ràng, bảo vệ người dùng và tạo được cơ hội sửa sai trước khi chi phí cùng cam kết trở nên quá lớn.

## Tài liệu tham khảo

- [Strategyzer: Business Model Canvas](https://www.strategyzer.com/): Tra cứu khung mô hình kinh doanh, đặc biệt quan hệ giữa giá trị cung cấp, phân khúc khách hàng, dòng doanh thu và cơ cấu chi phí; tìm mục Business Model Canvas trên trang chính thức.
- [HM Treasury: The Green Book](https://www.gov.uk/): Tra cứu hướng dẫn thẩm định phương án, đối chứng, chi phí cơ hội, rủi ro và phân tích độ nhạy; tìm văn bản The Green Book của HM Treasury trên cổng chính thức. Đây là khung thẩm định công, cần điều chỉnh theo phạm vi quyết định sản phẩm thay vì áp dụng máy móc.
- [IFRS Foundation: IFRS 15 Revenue from Contracts with Customers](https://www.ifrs.org/): Tra cứu nguyên tắc ghi nhận doanh thu từ hợp đồng với khách hàng để trao đổi chính xác với tài chính; không đồng nhất doanh số giao dịch, tiền thu và doanh thu ghi nhận. Mô hình tăng thêm trong bài không thay cho báo cáo kế toán theo chuẩn áp dụng.
