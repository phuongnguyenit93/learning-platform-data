# Phối hợp với thiết kế về khả năng tiếp cận và nhu cầu đa dạng

> **Trọng tâm bài học:** PM phối hợp với thiết kế để biến rào cản trong nhiệm vụ của người dùng thành yêu cầu, phương án và bằng chứng nghiệm thu cụ thể. **Nguyên tắc cốt lõi:** đánh giá khả năng hoàn thành độc lập trên cả luồng thành công lẫn lỗi và phục hồi, không lấy vẻ đẹp của mockup hoặc kết quả trung bình thay cho kiểm chứng nhu cầu đa dạng.

## Mục tiêu học tập

- Phân biệt khả năng tiếp cận, tính dễ sử dụng và thiết kế bao trùm bằng tác động lên một nhiệm vụ cụ thể.
- Lập ma trận nhu cầu, rào cản, tác động và bằng chứng để viết brief không khóa sẵn giải pháp.
- Viết tiêu chí nghiệm thu quan sát được cho chọn lựa, nhập liệu, thông báo kết quả và phục hồi sau lỗi.
- Thiết kế kế hoạch kiểm chứng phân biệt việc kiểm tra được trên mẫu tĩnh với hành vi cần bản triển khai và người dùng liên quan.
- Phân tích số đếm, mẫu số và giới hạn nghiên cứu để quyết định sửa lỗi, giảm phạm vi hoặc mở rộng phát hành.

Trong quản lý sản phẩm, một giải pháp chỉ tạo ra giá trị khi những người mà sản phẩm phục vụ có thể sử dụng giải pháp đó trong hoàn cảnh thực tế. Luồng đăng ký có vẻ gọn trên bản thiết kế nhưng vẫn có thể loại trừ người dùng nếu yêu cầu kéo thả chính xác, chỉ thông báo bằng màu sắc, dùng từ khó hiểu hoặc mất toàn bộ dữ liệu khi kết nối chập chờn.

Phối hợp với thiết kế về khả năng tiếp cận không phải là yêu cầu nhà thiết kế “kiểm tra thêm accessibility” trước khi bàn giao. Product Manager (PM) cần cùng nhà thiết kế xác định ai có thể bị bỏ lại, rào cản xuất hiện ở đâu, mức độ ảnh hưởng đến công việc cần hoàn thành và bằng chứng nào cho thấy phương án đã cải thiện. Những quyết định này liên quan trực tiếp đến xác định vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng, lộ trình, ra mắt và đo lường sản phẩm.

Bài học tập trung vào cách hợp tác để thiết kế một giải pháp chung có khả năng phục vụ nhu cầu đa dạng. PM không cần thay nhà thiết kế quyết định từng chi tiết giao diện, nhưng phải làm rõ kết quả cần đạt và bảo đảm những rào cản quan trọng có người chịu trách nhiệm xử lý.

## 1. Hiểu đúng điều cần cùng nhau giải quyết

### 1.1. Khả năng tiếp cận, tính dễ sử dụng và thiết kế bao trùm

**Khả năng tiếp cận** là khả năng người có những đặc điểm và cách tương tác khác nhau có thể nhận biết thông tin, vận hành giao diện, hiểu nội dung và hoàn thành nhiệm vụ. Trong sản phẩm số, điều này đặc biệt liên quan đến người khuyết tật và người sử dụng công nghệ hỗ trợ, chẳng hạn trình đọc màn hình, thiết bị điều khiển thay thế hoặc công cụ phóng đại.

**Tính dễ sử dụng** nói đến việc người dùng hoàn thành nhiệm vụ có hiệu quả, ít sai sót và không phải bỏ ra nỗ lực không cần thiết. Một giao diện có thể cho phép truy cập bằng bàn phím nhưng vẫn khó dùng nếu thứ tự thao tác rối hoặc nhãn nút mơ hồ.

**Thiết kế bao trùm** là cách làm chủ động nhận diện sự đa dạng và đưa những người có nguy cơ bị loại trừ vào quá trình tạo giải pháp. Nó giúp nhóm đặt câu hỏi về giả định của mình: “Ai chưa được đại diện trong nghiên cứu?”, “Phương án này đang mặc định người dùng có thiết bị, kỹ năng hoặc khả năng nào?”.

Ba khái niệm có phần giao nhau nhưng không thay thế nhau. Điểm hài lòng trung bình cao không chứng minh rằng người sử dụng trình đọc màn hình có thể hoàn tất đăng ký. Ngược lại, kiểm tra kỹ thuật đạt một bộ tiêu chí cũng chưa chứng minh nội dung đủ dễ hiểu với người lần đầu sử dụng.

### 1.2. Mô tả rào cản thay vì gắn nhãn con người

Một nhu cầu có thể gắn với đặc điểm lâu dài, trạng thái tạm thời hoặc hoàn cảnh sử dụng:

| Nhu cầu cần được hỗ trợ | Hoàn cảnh có thể gặp | Rào cản cần tìm trong giải pháp |
|---|---|---|
| Nhận biết nội dung không chỉ bằng thị giác | Người mù dùng trình đọc màn hình | Nút không có tên, trạng thái mới không được thông báo |
| Đọc ở kích thước phù hợp | Người thị lực kém, người cần phóng to chữ | Nội dung bị cắt, nút xác nhận biến mất khi tăng cỡ chữ |
| Thao tác không cần độ chính xác cao | Người hạn chế vận động tay, người đang bị chấn thương | Vùng chạm nhỏ, chỉ kéo thả mới chọn được một mục |
| Tiếp nhận nội dung không cần âm thanh | Người khiếm thính, người ở nơi không thể bật loa | Hướng dẫn quan trọng chỉ có trong lời nói |
| Hiểu và ra quyết định từng bước | Người ít kinh nghiệm số, người đang mệt hoặc căng thẳng | Thuật ngữ nội bộ, quá nhiều lựa chọn, lỗi không chỉ cách sửa |
| Hoàn thành với tài nguyên hạn chế | Người dùng máy cấu hình thấp hoặc kết nối không ổn định | Tải nội dung nặng, mất biểu mẫu khi gửi thất bại |
| Hiểu đúng ngôn ngữ và quy ước | Người dùng ngôn ngữ khác, người chưa quen định dạng ngày giờ | Viết tắt khó hiểu, định dạng ngày nhập nhằng, thiếu múi giờ |

Không suy từ một đặc điểm sang toàn bộ năng lực của một người. Người lớn tuổi không đương nhiên thiếu kỹ năng số; người khuyết tật không mặc nhiên cần giao diện đơn giản hóa. Hãy hỏi về cách họ thực hiện công việc, công cụ họ sử dụng và rào cản họ thực sự gặp.

Các nhu cầu cũng có thể giao nhau. Một người có thể vừa dùng trình đọc màn hình, vừa thao tác bằng một ngôn ngữ thứ hai trên kết nối chậm. Phân loại nhu cầu giúp nhóm đặt câu hỏi, không phải chia người dùng vào những chiếc hộp cố định.

### 1.3. Thay câu hỏi “có hỗ trợ không?” bằng một nhiệm vụ cụ thể

Yêu cầu “giao diện phải thân thiện với mọi người” quá rộng để thiết kế hoặc nghiệm thu. Một phát biểu hữu ích hơn là:

> Người đăng ký có thể tìm lớp, chọn một suất còn chỗ, kiểm tra thông tin và nhận xác nhận mà không bắt buộc dùng chuột, không phải phân biệt màu và không cần nhờ người khác nhập hộ.

Phát biểu này chỉ rõ nhiệm vụ, một số rào cản cần loại bỏ và mức độ độc lập mong muốn. Nhóm vẫn phải xác định thêm các cách tương tác, môi trường và tình huống cần kiểm tra; một câu yêu cầu không thể bao phủ mọi trường hợp.

## 2. Phân vai để không biến khả năng tiếp cận thành việc của riêng thiết kế

### 2.1. Trách nhiệm bổ sung cho nhau

| Vai trò | Đóng góp chính | Không nên bị hiểu thành |
|---|---|---|
| PM | Làm rõ vấn đề, phạm vi phục vụ, kết quả, mức độ ưu tiên, điều kiện ra mắt và kế hoạch đo lường | Người phê duyệt màu sắc thay nhà thiết kế hoặc đẩy trách nhiệm tiếp cận sang QA |
| Nhà thiết kế sản phẩm | Khảo sát tương tác, kiến trúc thông tin, phương án thị giác, trạng thái và trải nghiệm xuyên luồng | Người tự suy đoán mọi nhu cầu mà không có người dùng tham gia |
| Nghiên cứu người dùng | Đề xuất mẫu nghiên cứu, phương pháp và cách diễn giải bằng chứng | Bên chỉ mời những người dễ tuyển nhất |
| Thiết kế nội dung | Làm rõ nhãn, hướng dẫn, lựa chọn, thông báo lỗi và xác nhận | Bên sửa câu chữ sau khi luồng đã khóa |
| Kỹ thuật | Kiểm tra tính khả thi, hành vi thực tế, hỗ trợ công nghệ trợ giúp và ràng buộc nền tảng | Bên chỉ sao chép hình ảnh từ bản thiết kế |
| QA hoặc chuyên gia tiếp cận | Xây dựng kiểm tra, xác minh rào cản, kiểm tra hồi quy và hỗ trợ diễn giải tiêu chí kỹ thuật | Bên có thể bảo đảm chất lượng toàn bộ chỉ bằng công cụ quét |
| Hỗ trợ khách hàng | Cung cấp dấu hiệu khó khăn, cách người dùng đang xoay xở và nhu cầu hỗ trợ sau ra mắt | Kênh thay thế lâu dài cho một luồng tự phục vụ không sử dụng được |

Ở nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Điều quan trọng là từng đầu việc có chủ sở hữu rõ ràng, không phải phải có đủ chức danh.

### 2.2. Những thỏa thuận cần chốt từ đầu

PM và nhà thiết kế nên thống nhất trước khi chọn phương án:

- Luồng nào là luồng cốt lõi của lần phát hành này và đâu là điểm bắt đầu, kết thúc.
- Những nhu cầu đã có bằng chứng, những nhu cầu đang là giả định và những nhóm chưa được tiếp cận trong nghiên cứu.
- Các chuẩn, quy ước nền tảng và yêu cầu liên quan mà nhóm sẽ dùng để thiết kế, triển khai và kiểm tra. Nếu dùng WCAG làm một nguồn tiêu chí, cần thống nhất rõ phạm vi áp dụng; không gắn nhãn “đạt chuẩn” chỉ từ một lần xem mockup.
- Những lỗi nào phải chặn ra mắt, ai quyết định và bằng chứng nào cho phép đóng lỗi.
- Thời điểm kỹ thuật và người kiểm thử tham gia, thay vì chờ đến khi thiết kế được xem là hoàn tất.
- Cách ghi nhận quyết định, vấn đề còn mở và lịch kiểm tra lại.

Nếu chưa có đủ chuyên môn để đánh giá một yêu cầu, PM phải đưa nhu cầu thẩm định vào kế hoạch. Không dùng câu “thiết kế nói là ổn” thay cho bằng chứng kiểm chứng.

## 3. Biến nhu cầu đa dạng thành đầu vào thiết kế

### 3.1. Bắt đầu bằng hành trình công việc

Cùng nhà thiết kế đi qua từng bước mà người dùng cần làm, bao gồm các nhánh không thành công:

```mermaid
flowchart TD
    A["Tìm thông tin"] --> B["Hiểu lựa chọn và tình trạng còn chỗ"]
    B --> C["Chọn suất bằng cách tương tác phù hợp"]
    C --> D["Nhập và kiểm tra thông tin"]
    D --> E["Gửi yêu cầu đăng ký"]
    E --> F{"Kết quả đã được xác minh?"}
    F -->|Thành công| G["Nhận xác nhận và kiểm tra chi tiết"]
    F -->|Lỗi dữ liệu đã xác định| H["Biết trường cần sửa và giữ dữ liệu đúng"]
    H --> D
    F -->|Chưa rõ kết quả| I["Kiểm tra trạng thái yêu cầu trước khi gửi lại"]
    I --> F
```

Nhánh chưa rõ kết quả phải có thông báo và đường kiểm tra hoặc hỗ trợ phù hợp, không buộc người dùng thử lại vô hạn. Nhánh hủy trước khi gửi đưa người dùng về danh sách mà không tạo đăng ký; sau khi đã gửi, cần xác minh kết quả trước khi coi yêu cầu không còn hiệu lực.

Ở mỗi bước, hỏi bốn câu:

1. Người dùng cần biết điều gì để đi tiếp?
2. Người dùng cần thực hiện hành động nào và bằng những cách nào?
3. Điều gì xảy ra nếu họ không nhận biết, không thao tác hoặc hiểu nhầm?
4. Người dùng có tự phục hồi được mà không mất dữ liệu hoặc bị thiệt hại không?

Đừng dừng ở màn hình chính. Các trạng thái tải, rỗng, hết chỗ, lỗi dữ liệu, lỗi mạng, hết phiên và xác nhận thành công đều có thể chặn nhiệm vụ. Cửa sổ bật lên của nhà cung cấp bên ngoài cũng là một phần của trải nghiệm nếu người dùng bắt buộc đi qua nó.

### 3.2. Lập ma trận nhu cầu, rào cản và bằng chứng

Một ma trận nhỏ giúp PM trao đổi cụ thể với thiết kế, không cần biến mỗi cuộc thảo luận thành một danh sách rất dài.

| Bước công việc | Nhu cầu | Rào cản giả định hoặc đã quan sát | Tác động | Cần kiểm chứng |
|---|---|---|---|---|
| Chọn suất học | Nhận biết suất còn chỗ không dựa vào màu | Chỉ dùng xanh và xám để thể hiện tình trạng | Có thể chọn nhầm hoặc không chọn được | Nhãn trạng thái và trạng thái điều khiển có đủ rõ không? |
| Di chuyển trong biểu mẫu | Dùng bàn phím hoặc công nghệ hỗ trợ | Thứ tự di chuyển khác với thứ tự nội dung | Mất định hướng hoặc bỏ sót trường bắt buộc | Thứ tự và tên các trường trên bản chạy thực tế |
| Sửa thông tin | Hiểu lỗi và biết cách xử lý | Chỉ hiện “Dữ liệu không hợp lệ” | Thử nhiều lần hoặc bỏ cuộc | Người dùng có tự sửa đúng trường mà không được gợi ý không? |
| Gửi đăng ký | Không mất công việc khi mạng lỗi | Xóa toàn bộ biểu mẫu sau lỗi gửi | Phải làm lại, có thể gửi trùng | Có giữ thông tin và phân biệt được đang gửi, thất bại, thành công không? |
| Đọc xác nhận | Đọc được khi tăng kích thước chữ | Nội dung dài che nút quay lại | Không kiểm tra được kết quả | Bố cục còn đầy đủ và thao tác được sau khi tăng chữ không? |

Tách rõ **rào cản đã quan sát** và **rủi ro chưa kiểm chứng**. Chúng đều đáng quan tâm nhưng không có cùng mức độ chắc chắn. Khi chưa có bằng chứng, viết “cần kiểm chứng” thay vì mô tả suy đoán như một kết quả nghiên cứu.

### 3.3. Viết brief đủ để thiết kế khám phá phương án

Một bản giao việc tốt không khóa sẵn giải pháp bằng câu “thêm nút accessibility”. Có thể dùng cấu trúc sau:

```text
Công việc của người dùng:
  Tự đăng ký một suất học phù hợp và biết chắc kết quả đăng ký.

Phạm vi:
  Từ danh sách suất học đến xác nhận; bao gồm hết chỗ, nhập sai và lỗi gửi.

Vấn đề đã quan sát:
  [Mô tả hành vi cụ thể, nguồn và thời điểm quan sát.]

Nhu cầu phải hỗ trợ:
  Không phụ thuộc màu; có đường thao tác không kéo thả;
  nội dung đọc và điều khiển được với các cách tương tác trong phạm vi kiểm thử.

Kết quả mong muốn:
  Hoàn thành nhiệm vụ độc lập; nhận biết và sửa được lỗi;
  không mất dữ liệu chỉ vì một lần gửi thất bại.

Ràng buộc:
  Nền tảng, hệ thống thiết kế, thời hạn và phụ thuộc đã được xác nhận.

Câu hỏi còn mở:
  [Ai trả lời? Kiểm tra bằng cách nào? Trước quyết định nào?]

Bằng chứng nghiệm thu:
  Kiểm tra hành vi trên bản triển khai, kết quả nhiệm vụ với người dùng,
  và danh sách rào cản còn mở cùng quyết định xử lý.
```

Nhà thiết kế có thể đề xuất nhiều cách đáp ứng kết quả. PM bảo vệ vấn đề cần giải quyết và điều kiện thành công, không biến mọi giả thuyết ban đầu thành yêu cầu cố định.

## 4. Cùng đánh giá phương án bằng các tình huống cụ thể

### 4.1. Nhìn xuyên qua bề mặt thị giác

Khi duyệt thiết kế, không chỉ hỏi “màn hình này có rõ không?”. Cần mô tả người dùng thực sự đi qua luồng như thế nào.

**Nhận biết nội dung và trạng thái**

- Thông tin quan trọng có bị mã hóa chỉ bằng màu, vị trí, hình ảnh hoặc âm thanh không?
- Chữ, biểu tượng, đường viền và trạng thái điều khiển có đủ dễ phân biệt trong bối cảnh sử dụng đã chọn không?
- Khi dùng trình đọc màn hình, tên, vai trò và trạng thái của điều khiển có thể được truyền đạt có ý nghĩa không? Đây là điều cần kiểm tra trên cách triển khai, không chỉ trên hình ảnh.
- Nội dung nghe nhìn có phương án tương đương thích hợp, chẳng hạn phụ đề và mô tả nội dung cần thiết, theo loại nội dung và nhu cầu không?

**Thao tác và định hướng**

- Một hành động thiết yếu có bị buộc thực hiện bằng kéo thả, vuốt hoặc thao tác chính xác không?
- Có thể nhận ra vị trí đang thao tác và di chuyển theo thứ tự hợp lý không?
- Khi mở hộp thoại, đóng hộp thoại hoặc nhận lỗi, người dùng có biết mình đang ở đâu không?
- Vùng thao tác và khoảng cách giữa các lựa chọn có phù hợp với cách nhập liệu dự kiến không?
- Thời gian giới hạn có thật sự cần thiết? Nếu có, nhóm đã làm rõ cách cảnh báo, tiếp tục hoặc phục hồi trong phạm vi cho phép chưa?

**Hiểu nội dung và sửa lỗi**

- Nhãn có mô tả kết quả của hành động, hay chỉ ghi “Tiếp”, “OK”, “Thực hiện” ở mọi nơi?
- Có nói rõ dữ liệu nào bắt buộc, vì sao cần và định dạng nào được chấp nhận không?
- Lỗi có chỉ ra vấn đề, vị trí và cách sửa bằng ngôn ngữ trung tính không?
- Trước một hành động khó đảo ngược, người dùng có cơ hội kiểm tra và chỉnh sửa không?
- Nếu người dùng cần hỗ trợ, cách liên hệ có phù hợp với những cách giao tiếp khác nhau không?

**Thích ứng và hoàn cảnh sử dụng**

- Tăng chữ, phóng to hoặc thay đổi kích thước màn hình có làm mất thông tin thiết yếu không?
- Chuyển động có thực sự phục vụ hiểu biết và thao tác? Có phương án phù hợp khi người dùng muốn giảm chuyển động không?
- Luồng còn hoạt động khi tải chậm hoặc một yêu cầu thất bại không?
- Dịch sang ngôn ngữ khác có làm mất nghĩa, cắt nhãn hoặc đổi cách hiểu ngày giờ không?

Đây là những câu hỏi thảo luận, không phải bộ tiêu chuẩn kỹ thuật đầy đủ. PM cần cùng thiết kế, kỹ thuật và QA chuyển chúng thành tiêu chí phù hợp nền tảng và có cách kiểm tra.

### 4.2. Viết tiêu chí nghiệm thu quan sát được

So sánh hai cách viết:

| Yêu cầu mơ hồ | Tiêu chí hữu ích hơn |
|---|---|
| Màu dễ nhìn | Suất “Còn chỗ” và “Hết chỗ” có nhãn bằng chữ; người dùng không cần phân biệt màu để biết trạng thái |
| Hỗ trợ bàn phím | Trong luồng thuộc phạm vi, mọi hành động cần để hoàn thành đều có thể thực hiện bằng bàn phím; thứ tự thao tác hợp lý, vị trí đang thao tác nhìn thấy được và không bị kẹt trong một vùng |
| Lỗi thân thiện | Sau khi gửi thiếu thông tin, người dùng biết trường nào cần sửa, lý do và cách sửa; dữ liệu hợp lệ đã nhập được giữ lại |
| Hỗ trợ trình đọc màn hình | Các trường có tên có ý nghĩa; thông tin bắt buộc, lỗi và kết quả gửi được truyền đạt; kiểm tra bằng các cấu hình đã thống nhất |
| Chạy tốt trên di động | Với kích thước màn hình và cỡ chữ trong phạm vi kiểm thử, nội dung cốt lõi và điều khiển không bị che hoặc cắt khiến không hoàn thành được nhiệm vụ |
| Không gây rối | Với lựa chọn giảm chuyển động, thông tin cần thiết vẫn được thể hiện mà không buộc người dùng xem hiệu ứng chuyển động không thiết yếu |

Mỗi tiêu chí cần thêm phạm vi kiểm thử và người xác minh. Ví dụ, “cấu hình đã thống nhất” phải được ghi rõ trong kế hoạch của nhóm, không để trở thành lời hứa hỗ trợ mọi kết hợp thiết bị và công nghệ hỗ trợ.

Không xem một tiêu chí đơn lẻ là bằng chứng toàn bộ luồng đã tiếp cận được. Nhãn bằng chữ có thể giải quyết sự phụ thuộc màu nhưng chưa giải quyết nút không thao tác được bằng bàn phím.

### 4.3. Xử lý bất đồng bằng bằng chứng và mức độ ảnh hưởng

Khi nhà thiết kế muốn lịch tương tác trực quan còn PM lo tăng độ phức tạp, hãy quay lại công việc cần hoàn thành:

1. Người dùng cần chọn ngày và suất, hay thực sự cần kéo một thẻ vào lịch?
2. Cách tương tác nào tạo ra rào cản, với ai và nghiêm trọng đến đâu?
3. Có phương án dùng cùng dữ liệu nhưng cho phép lựa chọn bằng danh sách hoặc điều khiển đơn giản hơn không?
4. Phương án đó ảnh hưởng gì đến hiệu quả của người dùng khác, chi phí duy trì và độ nhất quán?
5. Cần thử nghiệm điều gì để chọn, thay vì tranh luận theo sở thích?

Một đường tương tác thay thế chỉ hữu ích khi đủ chức năng, dễ tìm và được duy trì ngang với đường chính. Một nút “liên hệ hỗ trợ” không tương đương khả năng tự hoàn thành nếu người dùng phải chờ trong khi người khác đăng ký ngay.

## 5. Tổ chức nghiên cứu và kiểm chứng một cách tôn trọng

### 5.1. Tuyển theo nhu cầu liên quan đến giả thuyết

Nếu rủi ro chính nằm ở thao tác bằng bàn phím và biểu mẫu nhiều bước, cần có người thực sự sử dụng các cách tương tác đó. Chỉ mời những người thuận tiện tiếp cận rồi hỏi “giao diện có dễ không?” sẽ khó phát hiện rào cản cần tìm.

Kế hoạch nên nêu:

- Giả thuyết cần kiểm chứng và nhiệm vụ quan sát.
- Các nhu cầu, công cụ hoặc hoàn cảnh phải được đại diện.
- Cách mời, phương thức trao đổi và hình thức tham gia phù hợp.
- Thời gian, hỗ trợ tiếp cận và thù lao nếu có.
- Quyền dừng, phạm vi ghi âm hoặc ghi hình và cách bảo vệ dữ liệu.
- Giới hạn mẫu: kết quả cho biết điều gì và chưa cho biết điều gì.

Hỏi người tham gia họ cần điều chỉnh gì để tham gia, thay vì mặc định theo chẩn đoán hoặc yêu cầu họ công khai thông tin sức khỏe không cần thiết. Nếu họ thường dùng công cụ hỗ trợ riêng, ưu tiên bối cảnh quen thuộc khi khả thi.

Không coi việc một thành viên nhóm nhắm mắt, đeo găng tay hoặc tắt âm thanh là thay thế cho trải nghiệm của người khuyết tật. Các thử nghiệm như vậy có thể gợi câu hỏi về thiết kế nhưng không tạo ra bằng chứng tương đương nghiên cứu với người có kinh nghiệm sử dụng thực tế.

### 5.2. Chọn đúng mức độ của mẫu thử

- **Bản phác thảo và mẫu tĩnh** giúp trao đổi cấu trúc, nhãn và thứ tự thông tin. Chúng không đủ để kết luận về hành vi của công nghệ hỗ trợ.
- **Mẫu tương tác** giúp kiểm tra luồng và cách ra quyết định, nhưng công cụ tạo mẫu có thể không tái hiện đầy đủ bàn phím, nội dung ngữ nghĩa hoặc thông báo trạng thái.
- **Bản triển khai có thể chạy** cho phép xác minh hành vi thực tế với các cách nhập liệu, công cụ hỗ trợ, cỡ chữ và trạng thái hệ thống trong phạm vi đã chọn.

PM cần ghi giới hạn này vào kết quả nghiên cứu. “Người dùng hiểu cách chọn suất trên prototype” khác với “luồng chọn suất vận hành được bằng trình đọc màn hình trên sản phẩm”.

### 5.3. Quan sát sự độc lập và khả năng phục hồi

Nhiệm vụ nghiên cứu nên đặt mục tiêu, không tiết lộ cách dùng giao diện:

> “Bạn muốn đăng ký lớp kỹ năng vào chiều thứ Bảy. Hãy tìm một suất phù hợp, đăng ký và cho biết bạn dựa vào đâu để biết đăng ký đã thành công.”

Không hướng dẫn ngay rằng phải bấm nút nào. Khi cần trợ giúp để tiếp tục buổi thử, ghi lại thời điểm và mức độ trợ giúp. Nếu người điều phối chỉ từng thao tác rồi đánh dấu “hoàn thành”, dữ liệu sẽ che mất rào cản.

Với mỗi vấn đề, ghi:

```text
Nhiệm vụ và bước xảy ra:
Cách tương tác, thiết bị hoặc hoàn cảnh liên quan:
Hành vi quan sát được:
Điều người tham gia nói, nếu có:
Ảnh hưởng đến khả năng hoàn thành độc lập:
Cách người dùng phục hồi và trợ giúp đã nhận:
Giả thuyết nguyên nhân, tách khỏi quan sát:
Mức độ ảnh hưởng, chủ sở hữu và bước kiểm chứng tiếp:
```

Có thể kết hợp kiểm tra tự động, rà soát thủ công và thử với người dùng. Mỗi cách tìm được những loại vấn đề khác nhau; công cụ tự động không đánh giá đầy đủ ý nghĩa của nội dung hoặc việc một người có hiểu kết quả đăng ký không.

## 6. Sản phẩm mẫu: cải tiến luồng đăng ký lớp học

Toàn bộ tên sản phẩm, số liệu và kết quả trong phần này là dữ liệu giả định phục vụ học tập, không phải bằng chứng về một sản phẩm đang hoạt động.

### 6.1. Bối cảnh và vấn đề

Sản phẩm **Lớp Gần Nhà** giúp người dùng tìm và đăng ký các lớp kỹ năng cộng đồng. Luồng cốt lõi của lần cải tiến là tìm suất còn chỗ, nhập thông tin liên hệ và nhận xác nhận. Nhóm muốn người dùng tự hoàn thành thay vì phải nhờ nhân viên hỗ trợ.

Mẫu thử ban đầu có ba vấn đề được ghi nhận trong một buổi rà soát thiết kế:

1. Suất học được phân biệt bằng màu xanh hoặc xám, không có nhãn trạng thái.
2. Muốn chọn suất, người dùng phải kéo thẻ từ danh sách vào vùng lịch.
3. Khi gửi lỗi, biểu mẫu bị làm trống và chỉ hiện thông báo “Có lỗi xảy ra”.

Đây là các rủi ro thiết kế và hành vi đã quan sát trên mẫu thử. Chưa có dữ liệu cho phép kết luận bao nhiêu người ngoài thực tế sẽ bỏ đăng ký vì từng rủi ro.

### 6.2. Trao đổi giữa PM và nhà thiết kế

PM không giao việc theo kiểu “thêm một chế độ dành cho người khuyết tật”. Hai bên viết lại vấn đề:

> Người đăng ký cần biết suất nào còn chỗ, chọn được suất bằng cách thao tác phù hợp và sửa được lỗi gửi mà không phải nhập lại thông tin đã đúng.

Nhóm cân nhắc hai phương án:

| Phương án | Lợi ích dự kiến | Rủi ro hoặc chi phí cần xem xét |
|---|---|---|
| Giữ lịch kéo thả, bổ sung một đường chọn bằng danh sách đầy đủ chức năng | Duy trì cách nhìn lịch quen thuộc với một số người, có đường không kéo thả | Hai đường tương tác cần được duy trì, đồng bộ và kiểm tra; đường danh sách phải dễ tìm |
| Dùng danh sách suất theo ngày làm luồng mặc định, lịch chỉ là cách xem bổ sung | Tập trung vào công việc chọn suất, giảm phụ thuộc thao tác phức tạp | Cần kiểm chứng người thường nhìn lịch có tìm suất nhanh và hiểu rõ lựa chọn không |

Nhóm chọn làm mẫu phương án danh sách trước vì nó trực tiếp giải quyết nhiệm vụ cốt lõi với ít cơ chế tương tác hơn. Đây là quyết định trong bối cảnh giả định, không phải quy tắc rằng mọi sản phẩm lịch phải dùng danh sách.

### 6.3. Phạm vi thiết kế đã thống nhất

- Mỗi suất hiển thị ngày, giờ, địa điểm và nhãn “Còn chỗ” hoặc “Hết chỗ”.
- Chọn suất bằng điều khiển có tên rõ ràng, không bắt buộc kéo thả.
- Trước khi gửi, có phần tóm tắt suất đã chọn và thông tin liên hệ để kiểm tra, chỉnh sửa.
- Khi nhập sai, thông báo gắn với trường cần sửa, nói rõ yêu cầu và giữ dữ liệu hợp lệ.
- Khi lỗi kết nối, giải thích rằng chưa xác nhận được kết quả; không khẳng định đăng ký thất bại nếu hệ thống chưa xác minh. Cách thử lại phải tránh tạo đăng ký trùng.
- Sau khi gửi thành công, hiển thị kết quả rõ ràng trong ứng dụng. Email có thể bổ sung thông tin nhưng không là dấu hiệu duy nhất để biết kết quả.
- Kiểm tra luồng cốt lõi bằng bàn phím, trình đọc màn hình trong cấu hình đã chọn, cỡ chữ tăng và tình huống gửi lỗi.

Điểm quan trọng là PM, thiết kế và kỹ thuật cùng mô tả trạng thái chưa rõ kết quả. Một thông báo đẹp nhưng nói sai rằng “chưa đăng ký” có thể khiến người dùng gửi lại, gây ra vấn đề mới.

### 6.4. Sản phẩm bàn giao: bộ quy tắc và tiêu chí nghiệm thu

Để biến phạm vi trên thành đầu ra có thể dùng trong buổi bàn giao, nhóm lập gói **LGN-AC** dưới đây. Đây là đặc tả minh họa, không phải kết quả kiểm thử đã đạt. Dữ liệu kiểm thử bổ sung: suất A lúc 14:00 thứ Bảy, múi giờ Asia/Ho_Chi_Minh, tại Nhà văn hóa A, còn một chỗ; suất B lúc 15:00 cùng ngày đã hết chỗ. Người dùng nhập họ tên và email để nhận thông tin đăng ký; không cần cung cấp chẩn đoán sức khỏe.

**Luồng đầu-cuối cần nghiệm thu:** mở danh sách → nhận biết A còn chỗ và B hết chỗ → chọn A không cần kéo thả → điền thông tin → kiểm tra bản tóm tắt → gửi → nhận xác nhận chứa mã đăng ký, suất, giờ và địa điểm. Nhãn hành động cuối là “Xác nhận đăng ký”, không dùng “Giữ suất” khi hệ thống chưa thật sự giữ chỗ.

**Phạm vi kiểm tra minh họa:** bản web trên máy tính; thao tác bàn phím không dùng chuột; trình đọc màn hình NVDA với Firefox trên Windows; tăng chữ đến 200% trên cấu hình đó. QA ghi phiên bản thực tế và mã bản dựng vào báo cáo. Đây là phạm vi để thực thi bộ kiểm tra, không phải lời tuyên bố chỉ cần một cấu hình là hỗ trợ mọi người hay đạt toàn bộ WCAG.

| Mã | Given — Điều kiện đầu vào | When — Hành động | Then — Kết quả phải quan sát được | Chủ sở hữu và bằng chứng đóng |
|---|---|---|---|---|
| AC1 | Danh sách chứa A còn chỗ và B hết chỗ | Người dùng đọc danh sách mà không dựa vào màu | Mỗi suất có ngày, giờ, múi giờ, địa điểm và nhãn trạng thái; không cho chọn B như một suất còn chỗ | Thiết kế nội dung chốt nhãn; QA đối chiếu nội dung và trạng thái trên bản chạy |
| AC2 | Người dùng bắt đầu tại danh sách, chỉ dùng bàn phím | Chọn A, nhập dữ liệu hợp lệ, xem lại và xác nhận | Hoàn thành toàn luồng; thứ tự hợp lý, vị trí thao tác nhìn thấy được, không kẹt; có thể quay lại sửa trước khi gửi | Kỹ thuật sở hữu hành vi; QA lưu kết quả đi qua toàn luồng bằng bàn phím |
| AC3 | Họ tên hợp lệ nhưng email thiếu phần tên miền | Người dùng gửi biểu mẫu | Lỗi gắn với email, nêu cách sửa, người dùng đến được trường lỗi; họ tên và suất đã chọn được giữ; sửa email rồi tiếp tục được | Thiết kế và kỹ thuật sửa; QA kiểm tra lỗi, tên trường và đường phục hồi bằng cấu hình đã nêu |
| AC4 | Thông tin hợp lệ và A vẫn còn chỗ | Hệ thống xác nhận đăng ký thành công | Hiện mã đăng ký, suất, giờ, địa điểm; người dùng trình đọc màn hình nhận biết được kết quả mà không cần email hoặc người hướng dẫn | Kỹ thuật và QA kiểm tra thông báo trạng thái; nghiên cứu quan sát nhiệm vụ biết kết quả |
| AC5 | Một người khác lấy chỗ cuối của A sau lúc người dùng chọn | Hệ thống xác minh trước khi hoàn tất | Không báo thành công sai; thông báo A đã hết chỗ, cho quay lại danh sách chọn suất khác và giữ thông tin liên hệ trong phiên hiện tại | Kỹ thuật kiểm soát chỗ; QA dựng tình huống cạnh tranh và thử lại đường chọn |
| AC6 | Yêu cầu đã gửi nhưng mất kết nối trước khi nhận phản hồi | Người dùng mở lại trạng thái hoặc thử tiếp tục | Nêu “Chưa xác nhận được kết quả”; kiểm tra cùng yêu cầu trước khi tạo yêu cầu mới; nếu đã thành công thì hiện lại cùng mã đăng ký, không tạo đăng ký trùng | Kỹ thuật sở hữu tính nhất quán; QA mô phỏng mất phản hồi và đối chiếu bản ghi đăng ký |
| AC7 | Đang nhập hoặc xem xác nhận, chưa kết thúc phiên | Tăng kích thước chữ đến 200% trong cấu hình đã chọn | Nhãn, lỗi, tóm tắt và nút cần thiết không bị mất hoặc che làm chặn nhiệm vụ | Thiết kế bố cục và kỹ thuật xử lý; QA ghi kết quả ở các bước cốt lõi |
| AC8 | Hệ thống xác minh yêu cầu chưa được chấp nhận vì lỗi dịch vụ | Người dùng chọn thử lại sau thông báo | Phân biệt lỗi đã xác định với AC6; giữ dữ liệu trong phiên, cho thử lại an toàn và nhận biết kết quả mới; có đường hỗ trợ nếu vẫn không tiếp tục được | Kỹ thuật và hỗ trợ chốt đường phục hồi; QA kiểm tra cả thất bại lặp lại và lần phục hồi thành công |

Ba điểm phân tích thiết kế:

1. **Chọn danh sách mặc định, không xây một “luồng phụ” ít được duy trì:** nhiệm vụ là chọn suất chứ không phải kéo thả. Cùng một đường chính giúp giảm chênh lệch dữ liệu và chi phí kiểm tra; vẫn cần thử lại với người quen nhìn lịch.
2. **Tách lỗi đã biết khỏi chưa rõ kết quả:** AC6 không nói “đăng ký thất bại” chỉ vì không nhận phản hồi. Thiết kế thông báo và quy tắc chống trùng phải thống nhất với hệ thống, nếu không một câu nhãn có thể gây hành động lặp ngoài ý muốn.
3. **Nghiệm thu toàn hành trình, không chỉ từng thành phần:** AC2 và AC4 yêu cầu chọn, sửa và biết kết quả độc lập. Một điều khiển có tên đúng vẫn chưa đủ nếu người dùng không nhận ra xác nhận ở cuối luồng.

AC5 là nhánh biên về chỗ cuối; AC6 là ngoại lệ không chắc kết quả; AC8 là lỗi được xác minh. Với AC6 chưa thể xác minh ngay, thông báo vẫn giữ trạng thái chưa rõ và cung cấp đường kiểm tra/hỗ trợ, không tự coi là thất bại sau một số lần thử tùy ý. PM gắn từng rào cản chặn với quyết định phát hành ở mục 6.6, không đổi tiêu chí sang “đạt” chỉ vì đã có thiết kế mới.

### 6.5. Kết quả thử trên bản triển khai nhỏ

Giả sử nhóm mời 10 người thực hiện cùng một nhiệm vụ. Một người có thể thuộc nhiều nhóm nhu cầu; không cộng các hàng dưới đây thành tổng số người mới.

| Phạm vi quan sát | Số người | Hoàn thành độc lập | Cần trợ giúp | Không hoàn thành trong buổi thử |
|---|---:|---:|---:|---:|
| Toàn bộ mẫu | 10 | 7 | 2 | 1 |
| Người dùng trình đọc màn hình trong mẫu | 3 | 1 | 1 | 1 |
| Người thao tác chủ yếu bằng bàn phím trong mẫu | 4 | 2 | 1 | 1 |

Số liệu toàn mẫu cho thấy 7/10 người hoàn thành độc lập. Tuy nhiên, kết quả 1/3 ở nhóm dùng trình đọc màn hình là dấu hiệu cần điều tra ngay, không thể che bằng kết quả chung.

Quan sát chi tiết cho biết:

- Hai người gặp khó sau khi gửi biểu mẫu vì trạng thái thành công chỉ cập nhật bằng thị giác.
- Một người không hoàn thành do không nhận biết được trường đang có lỗi và không tìm được đường quay lại trường đó.
- Một số người khác hiểu nhãn “Giữ suất” là đã hoàn tất đăng ký, trong khi hệ thống vẫn còn bước xác nhận.

Những con số này chỉ mô tả mẫu thử. Không diễn giải 1/3 thành tỷ lệ của toàn bộ người dùng trình đọc màn hình trên thị trường. Cũng chưa có cơ sở khẳng định phương án mới tăng chuyển đổi so với phương án cũ, vì bảng này không cung cấp một phép so sánh phù hợp.

### 6.6. Quyết định sau kiểm chứng

PM, thiết kế và kỹ thuật cùng chốt:

1. **Chưa mở rộng ra mắt luồng mới** khi rào cản thông báo kết quả và sửa lỗi còn chặn nhiệm vụ độc lập.
2. Sửa hành vi truyền đạt trạng thái, đường quay lại trường lỗi và nhãn hành động; xác minh trên bản chạy thực tế.
3. Thử lại các nhiệm vụ bị chặn với người có nhu cầu liên quan, đồng thời kiểm tra hồi quy các bước đã hoạt động.
4. Sau khi xử lý các rào cản chặn, tiếp tục quan sát tỷ lệ hoàn thành và yêu cầu hỗ trợ khi phát hành theo phạm vi đã định.

Không chỉ sửa mockup rồi đóng vấn đề. Bằng chứng đóng lỗi cần bao gồm việc triển khai đúng hành vi và khả năng hoàn thành nhiệm vụ đã từng bị chặn.

## 7. Đưa quyết định vào ưu tiên, lộ trình và điều kiện ra mắt

### 7.1. Đánh giá mức độ ảnh hưởng trước khi tính tần suất

Nếu chỉ ưu tiên theo “số người bị ảnh hưởng nhân mức tăng doanh thu”, nhóm có thể liên tục đẩy rào cản của nhóm ít người xuống cuối danh sách. Một người không thể nộp biểu mẫu khác về bản chất với một người phải bấm thêm một lần.

Khi phân loại vấn đề, xem ít nhất các chiều:

- **Mức độ chặn công việc:** không thể hoàn thành, chỉ hoàn thành khi được giúp, hay chỉ bất tiện.
- **Vai trò của nhiệm vụ:** luồng cốt lõi, tác vụ hỗ trợ hay chức năng ít thiết yếu.
- **Khả năng phục hồi:** có đường thay thế thực sự tương đương không, có mất dữ liệu hoặc gửi nhầm không.
- **Phạm vi ảnh hưởng:** nhu cầu, cách tương tác và hoàn cảnh nào liên quan; bằng chứng chắc đến đâu.
- **Nguy cơ tác động:** có thể gây lộ thông tin, hiểu sai cam kết hoặc hành động ngoài ý muốn không.
- **Chi phí và phụ thuộc:** sửa ở thành phần dùng chung hay từng màn hình; cần phối hợp nhà cung cấp nào.

Chi phí là thông tin để chọn cách sửa và sắp xếp thực hiện, không tự biến một rào cản chặn luồng thành vấn đề nhẹ.

### 7.2. Chọn giảm phạm vi thay vì phát hành một luồng cốt lõi không dùng được

Nếu sắp tới hạn ra mắt mà tính năng kéo thả chưa có đường thao tác tương đương, một quyết định hợp lý có thể là bỏ kéo thả khỏi lần phát hành và giữ danh sách chọn suất đã được kiểm chứng. Nhóm vẫn cung cấp giá trị cốt lõi mà không buộc mọi người dùng cơ chế chưa sẵn sàng.

Với vấn đề chưa thể xử lý ngay, bản ghi quyết định cần có:

```text
Rào cản và nhiệm vụ bị ảnh hưởng:
Bằng chứng hiện có và điều chưa biết:
Lý do không thể xử lý trong phạm vi hiện tại:
Phương án thay thế, giới hạn và mức độ tương đương:
Quyết định về phạm vi phát hành:
Người chịu trách nhiệm:
Mốc xử lý và thời điểm xem xét lại:
Điều kiện khiến phải dừng hoặc thu hẹp phát hành:
```

Một ngoại lệ nội bộ có người ký nhận không làm rào cản biến mất và không tự chứng minh sản phẩm đáp ứng các yêu cầu bên ngoài. PM cần biết khi nào phải xin đánh giá chuyên môn thay vì tự kết luận.

### 7.3. Bàn giao hành vi, không chỉ bàn giao màn hình

Gói bàn giao giữa thiết kế, kỹ thuật và QA nên chỉ ra:

- Cấu trúc nội dung, nhãn và cách diễn đạt trạng thái.
- Thứ tự thao tác, vị trí thao tác khi mở hoặc đóng một thành phần và khi có lỗi.
- Các cách tương tác cần hỗ trợ trong phạm vi.
- Trạng thái tải, rỗng, hết chỗ, lỗi gửi, chưa rõ kết quả và thành công.
- Cách bố cục thích ứng khi nội dung dài hoặc cỡ chữ thay đổi.
- Tiêu chí nghiệm thu, cấu hình kiểm tra và người xác minh.
- Vấn đề đã biết, quyết định chưa chốt và phụ thuộc ngoài nhóm.

Nếu một lỗi xuất hiện ở thành phần dùng chung, thảo luận sửa tại nguồn để các màn hình liên quan cùng được hưởng lợi. Sau khi sửa vẫn cần kiểm tra trong từng ngữ cảnh sử dụng quan trọng; một thành phần đúng không bảo đảm toàn bộ hành trình đúng.

## 8. Đo lường sau ra mắt mà không che khuất người bị bỏ lại

### 8.1. Kết hợp kết quả công việc và tín hiệu rào cản

Nhóm có thể theo dõi các chỉ số sau, với định nghĩa rõ ràng:

| Chỉ số | Định nghĩa gợi ý | Cách diễn giải cần thận trọng |
|---|---|---|
| Hoàn thành nhiệm vụ độc lập trong nghiên cứu | Số người hoàn thành mà không được hướng dẫn thao tác / số người đã thử nhiệm vụ | Phụ thuộc mẫu, nhiệm vụ và bối cảnh; không tự đại diện cho toàn bộ người dùng |
| Tỷ lệ hoàn tất luồng trên sản phẩm | Số phiên bắt đầu luồng có xác nhận hoàn tất hợp lệ / số phiên bắt đầu đủ điều kiện đo | Không biết được người bỏ cuộc có gặp rào cản tiếp cận hay không nếu chỉ nhìn sự kiện |
| Khả năng tự phục hồi sau lỗi | Số lượt gặp lỗi được sửa và hoàn tất / số lượt gặp loại lỗi đó trong phạm vi quan sát | Cần phân biệt lỗi nhập liệu, lỗi mạng và lỗi hệ thống |
| Số rào cản chặn chưa được xử lý | Số vấn đề còn mở có bằng chứng chặn nhiệm vụ theo quy tắc phân loại đã thống nhất | Số ít có thể do ít kiểm tra; không mặc định ít lỗi nghĩa là chất lượng cao |
| Yêu cầu hỗ trợ liên quan đến rào cản | Phản ánh được phân loại theo nhiệm vụ và vấn đề | Không có phản ánh không đồng nghĩa không có vấn đề; một số người không thể gửi phản ánh |

Nếu đo theo phiên, phải định nghĩa một phiên bắt đầu lúc nào, kết thúc lúc nào và xử lý việc thử lại ra sao. Không chia số đăng ký thành công theo ngày cho số lượt mở màn hình của một khoảng thời gian khác rồi gọi đó là tỷ lệ hoàn tất.

### 8.2. Phân tách khi có căn cứ, bảo vệ thông tin cá nhân

Trong nghiên cứu có sự đồng ý, nhóm có thể so sánh kết quả theo nhu cầu hoặc cách tương tác liên quan. Khi báo cáo, nên nêu cả số đếm và mẫu số, cùng giới hạn của mẫu.

Trên sản phẩm, không cần suy đoán khuyết tật từ hành vi để có số đo đẹp hơn. Không tự thu thập thông tin nhạy cảm hoặc theo dõi công nghệ hỗ trợ chỉ để phân nhóm phân tích. Trước khi thu thập dữ liệu, xác định mục đích, mức cần thiết, cách xin đồng ý nếu áp dụng, quyền truy cập và thời gian lưu giữ.

Các nguồn thay thế hữu ích gồm nghiên cứu có sự đồng ý, kiểm tra kỹ thuật có chủ đích, phản hồi tự nguyện và phân loại yêu cầu hỗ trợ theo rào cản. Cần kết hợp chúng để hiểu vì sao người dùng gặp khó, không chỉ biết họ dừng ở bước nào.

### 8.3. Gắn phát hiện với một vòng điều chỉnh sản phẩm

Một chu trình sau ra mắt có thể là:

```mermaid
flowchart LR
    A["Phát hiện rào cản"] --> B["Xác minh nhiệm vụ và tác động"]
    B --> C["Chỉ định chủ sở hữu"]
    C --> D["Chọn cách sửa hoặc giảm phạm vi"]
    D --> E["Kiểm tra lại trên bản triển khai"]
    E --> F{"Rào cản chặn đã được xử lý?"}
    F -->|Chưa| D
    F -->|Đã có bằng chứng| G["Theo dõi kết quả và cập nhật quy ước dùng chung"]
    G --> A
```

Nếu báo cáo chỉ có “tỷ lệ chuyển đổi tăng” mà không kiểm tra các rào cản đã biết, nhóm chưa có đủ bằng chứng để kết luận trải nghiệm đã bao trùm hơn. Nếu lỗi đã sửa một lần nhưng quay lại ở màn hình khác, cần điều chỉnh thành phần, quy trình bàn giao hoặc kiểm tra hồi quy, không chỉ sửa tiếp từng điểm.

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Giao riêng cho thiết kế câu “làm accessibility” ngay trước bàn giao | Không rõ ai xử lý hành vi, ai xác minh; sửa hình nhưng luồng vẫn bị chặn | Ghi PM sở hữu điều kiện phát hành, thiết kế sở hữu phương án, kỹ thuật sở hữu hành vi, QA sở hữu kiểm tra; mỗi rào cản có một người theo dõi đến khi đóng |
| Kết luận “mọi người đều dùng được” vì đa số thích mockup | Nhầm đánh giá thị giác với khả năng vận hành; mẫu chưa đại diện nhu cầu liên quan | Sai: “Mockup rõ nên đạt”; đúng: ghi kết quả nhãn trên mẫu và kế hoạch kiểm tra bàn phím, công nghệ hỗ trợ trên bản chạy |
| Thêm nhãn bằng chữ nhưng vẫn chỉ cho kéo thả | Sửa tín hiệu nhận biết mà bỏ qua rào cản vận hành; người không kéo được vẫn không hoàn thành | Cho chọn cùng suất và cùng dữ liệu bằng điều khiển không kéo thả; đi hết luồng bằng bàn phím trước khi đóng vấn đề |
| Chỉ hiện “Có lỗi” rồi xóa toàn bộ biểu mẫu | Người dùng không biết sửa đâu và phải nhập lại; lời hứa dễ sử dụng không gắn với trạng thái lỗi | Chỉ trường và cách sửa, giữ dữ liệu đúng trong phiên; kiểm tra từ lúc nhập sai đến sửa và nhận xác nhận |
| Đổi lỗi mất phản hồi thành “Chưa đăng ký, hãy gửi lại” | Máy chủ có thể đã tạo đăng ký; người dùng bị dẫn đến tạo bản ghi trùng | Dùng trạng thái chưa rõ kết quả; kỹ thuật xác minh cùng yêu cầu trước khi cho tạo mới; thông báo và đường phục hồi phải cùng một quy tắc |
| Báo “7/10 hoàn thành nên ra mắt”, bỏ qua nhóm 1/3 | Kết quả chung che mất người bị chặn; mẫu nhỏ bị diễn giải như tỷ lệ thị trường | Báo cả số đếm, mẫu số, trợ giúp và giới hạn mẫu; điều tra nhiệm vụ bị chặn, kiểm tra lại sau sửa rồi mới quyết định mở rộng |

## Bài thực hành

Bốn bài dưới đây là các tình huống giả định độc lập, không cộng dữ liệu giữa các bài hoặc với sản phẩm mẫu. Làm lần lượt từ phát biểu vấn đề đến ngoại lệ, đọc bằng chứng và tổng hợp kế hoạch.

### Bài 1. Viết lại yêu cầu thiết kế ở mức nhiệm vụ

**Đầu vào:** Cổng đăng ký câu lạc bộ hiển thị trạng thái đầy/chưa đầy chỉ bằng màu; tên trường “Email liên hệ” biến mất khi bắt đầu gõ. Brief hiện tại ghi: “Thiết kế một giao diện đơn giản cho người lớn tuổi”. Chưa có nghiên cứu cho thấy tuổi giải thích hai rào cản này.

**Đầu ra:** viết lại một phát biểu vấn đề không gắn nhãn năng lực; lập hai hàng nhu cầu–rào cản–điều cần kiểm chứng; viết hai tiêu chí nghiệm thu quan sát được, mỗi tiêu chí tương ứng một rào cản. Không tự kết luận giao diện đã tiếp cận được chỉ từ hình ảnh.

### Bài 2. Thiết kế nhánh chưa rõ kết quả và hết chỗ

**Đầu vào:** Người dùng cổng đặt lịch đã nhập dữ liệu đúng và gửi yêu cầu R1 cho chỗ cuối. Ứng dụng mất phản hồi. Lần kiểm tra trạng thái sau đó có thể trả về: (A) R1 đã thành công với mã X1; (B) R1 bị từ chối vì chỗ đã được người khác lấy; (C) vẫn chưa xác minh được R1. Không có cơ sở coi C là B.

**Đầu ra:** tạo bảng ba nhánh gồm thông báo, hành động cho phép, dữ liệu được giữ trong phiên và điều kiện xác minh. Viết một quy tắc chống tạo trùng và hai kiểm tra phục hồi: nhánh A và nhánh B. Với C, nêu đường tiếp tục thay vì buộc gửi lại hoặc chờ vô hạn mà không có thông tin.

### Bài 3. Đọc kết quả nghiên cứu và chọn bước tiếp

**Đầu vào:** Bản web tra cứu trợ cấp được thử với 8 người: 5 hoàn thành độc lập, 2 cần người điều phối hướng dẫn thao tác, 1 không hoàn thành. Trong cùng mẫu có 3 người dùng trình đọc màn hình: 1 độc lập, 1 cần trợ giúp, 1 không hoàn thành. Hai người ở nhóm này gặp lỗi không nhận biết kết quả tra cứu mới; người cần trợ giúp chỉ làm tiếp sau khi được chỉ vị trí kết quả. Không có thử nghiệm so sánh trước–sau.

**Đầu ra:** tính hai tỷ lệ hoàn thành độc lập dưới dạng số đếm/mẫu số và phần trăm; nêu hai kết luận được hỗ trợ và hai kết luận không được hỗ trợ; đề xuất quyết định phát hành cùng một kế hoạch kiểm chứng sau sửa, ghi rõ người chịu trách nhiệm và bằng chứng cần giữ. Không cộng hai mẫu thành 11 người.

### Bài 4. Tổng hợp brief, nghiệm thu và kế hoạch kiểm chứng

Một nhóm đang thiết kế tính năng đăng ký tham gia buổi hướng dẫn trực tuyến. Đây là tình huống giả định độc lập, không dùng số liệu của ví dụ Lớp Gần Nhà.

Dữ kiện đã biết:

- Luồng gồm chọn buổi, nhập thông tin liên hệ, đồng ý các điều kiện cần thiết và xem xác nhận.
- Các buổi đã kín được phân biệt chỉ bằng màu nhạt.
- Tên trường nhập biến mất khi người dùng bắt đầu gõ.
- Lỗi thiếu thông tin chỉ hiện trong một thông báo ở đầu trang; không cho biết trường nào cần sửa.
- Bản thiết kế chưa thể hiện điều gì xảy ra khi gửi chậm hoặc lỗi mạng.
- Nhóm có một buổi để thống nhất phạm vi thiết kế trước khi triển khai. Chưa có nghiên cứu với người sử dụng công nghệ hỗ trợ.

Hãy tạo một đề xuất ngắn cho cuộc làm việc giữa PM và nhà thiết kế, gồm:

1. Phát biểu vấn đề theo công việc người dùng, không gắn nhãn một nhóm người là “khó sử dụng”.
2. Ma trận ít nhất bốn rào cản, tác động, điều đã biết và điều cần kiểm chứng.
3. Năm tiêu chí nghiệm thu có thể quan sát, bao phủ cả chọn buổi, nhập thông tin và nhận kết quả.
4. Kế hoạch kiểm chứng nêu rõ việc nào làm được trên mẫu thiết kế và việc nào cần bản triển khai.
5. Hai loại vấn đề nên chặn mở rộng phát hành cùng lý do, chủ sở hữu và cách xác minh đã xử lý.
6. Một chỉ số kết quả công việc và một nguồn bằng chứng định tính. Không đề xuất suy đoán tình trạng khuyết tật từ dữ liệu hành vi.

Dừng tại đây để tự làm trước khi mở đáp án.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

**Phát biểu vấn đề:** Người đăng ký cần biết câu lạc bộ nào còn nhận thành viên và kiểm tra được thông tin liên hệ khi đang điền, không phải dựa vào màu hoặc nhớ tên trường đã biến mất. Phát biểu này chỉ ra nhiệm vụ và rào cản thay vì suy đoán theo tuổi.

| Nhu cầu | Rào cản từ đầu vào | Điều cần kiểm chứng |
|---|---|---|
| Nhận biết trạng thái không dựa màu | Chỉ có tín hiệu màu | Nhãn và trạng thái điều khiển có được nhận biết bằng cách tương tác trong phạm vi không? |
| Biết mình đang nhập thông tin gì | Tên trường biến mất | Tên trường có tiếp tục hiển thị và được công nghệ hỗ trợ nhận biết khi có giá trị không? |

Hai tiêu chí: (1) Khi xem danh sách, mỗi câu lạc bộ có nhãn bằng chữ thể hiện còn nhận hay đã đầy, không cần phân biệt màu để xác định; (2) Khi email đã có dữ liệu, tên “Email liên hệ” vẫn nhìn thấy và trường có tên có ý nghĩa trên cấu hình công nghệ hỗ trợ đã chọn. Kiểm tra nhãn trên thiết kế chỉ là bước đầu; tên và trạng thái thực tế cần bản triển khai.

### Đáp án bài 2

| Nhánh | Thông báo và hành động | Dữ liệu trong phiên và cách xác minh |
|---|---|---|
| A | “Đặt lịch thành công”, hiển thị X1 cùng chi tiết; cho xem lại, không tạo yêu cầu mới để đặt cùng lịch | Hiện dữ liệu đã xác nhận; đối chiếu R1 với X1 và chỉ một bản ghi lịch được tạo |
| B | “Chỗ đã hết, yêu cầu này chưa được chấp nhận”; cho quay lại danh sách chọn chỗ khác | Giữ thông tin liên hệ hợp lệ, làm rõ suất cũ không còn hiệu lực; hệ thống xác minh trạng thái từ chối của R1 trước lời báo |
| C | “Chưa xác nhận được kết quả”; cho kiểm tra lại trạng thái R1 và đường hỗ trợ có tham chiếu R1 | Giữ dữ liệu trong phiên, không tự đổi thành thất bại; thông báo bước tiếp và cách lấy lại kết quả thay vì khuyến khích gửi thêm yêu cầu |

**Quy tắc chống trùng:** mọi lần lấy lại kết quả phải tham chiếu R1; nếu đã có X1 thì dùng lại kết quả đó. Chỉ bắt đầu yêu cầu đặt mới sau khi biết R1 không được chấp nhận và người dùng đã chọn bước tiếp. Kỹ thuật phải bảo đảm quy tắc ở hệ thống, không chỉ khóa một nút trên giao diện.

**Hai kiểm tra phục hồi:** (A) cho mất phản hồi sau khi đã tạo lịch, mở lại trạng thái và xác minh cùng X1, một bản ghi, người dùng nhận biết thành công; (B) cho mất phản hồi của kết quả từ chối, lấy lại R1, chọn suất khác từ danh sách, xác minh dữ liệu liên hệ còn trong phiên và chỉ suất mới được xác nhận. Cả hai kiểm tra phải đi đến kết quả nhận biết được bằng cách tương tác trong phạm vi, vì “không tạo trùng” mà người dùng vẫn không biết kết quả chưa đủ.

### Đáp án bài 3

- Toàn mẫu: **5/8 = 62,5%** hoàn thành độc lập. Nhóm dùng trình đọc màn hình: **1/3 ≈ 33,3%**; ba người này đã nằm trong tám người. Hai ca được trợ giúp không tính vào hoàn thành độc lập vì người điều phối đã chỉ thao tác.
- Hai kết luận được hỗ trợ: trong mẫu còn nhiệm vụ không hoàn thành độc lập; việc không nhận biết kết quả mới là rào cản được quan sát cần xử lý và kiểm tra lại. Chưa kết luận nguyên nhân triển khai chính xác chỉ từ quan sát này.
- Hai kết luận chưa được hỗ trợ: “33,3% là tỷ lệ của toàn bộ người dùng trình đọc màn hình”; “bản mới làm tăng chuyển đổi so với bản trước”. Mẫu không đại diện thị trường và không có phép so sánh trước–sau.
- **Quyết định gợi ý:** chưa mở rộng phát hành luồng mới khi rào cản còn chặn người dùng. PM chịu trách nhiệm phạm vi; thiết kế và kỹ thuật cùng tìm nguyên nhân, xác định cách truyền đạt kết quả; QA kiểm tra hành vi trên cấu hình đã ghi và nghiên cứu mời người có nhu cầu liên quan làm lại nhiệm vụ không được chỉ thao tác. Giữ bản dựng, cấu hình, bước tái hiện, số đếm độc lập/trợ giúp/không hoàn thành và ghi chép quan sát sau sửa. Kết quả thử lại hỗ trợ quyết định tiếp theo, không tự trở thành tuyên bố đạt mọi tiêu chuẩn.

### Đáp án bài 4

**Phát biểu vấn đề:** Người dùng cần xác định được buổi còn chỗ, nhập và sửa thông tin, rồi biết chắc mình đã đăng ký hay chưa mà không phải dựa vào màu hoặc nhờ người khác hướng dẫn từng bước.

**Bốn rào cản tiêu biểu:**

| Rào cản | Tác động có thể có | Điều đã biết | Cần kiểm chứng |
|---|---|---|---|
| Chỉ dùng màu cho tình trạng kín chỗ | Hiểu nhầm khả năng đăng ký | Thiết kế đang thiếu tín hiệu bằng chữ | Nhãn và hành vi trạng thái trên bản triển khai |
| Mất nhãn khi nhập | Khó kiểm tra mình đang điền trường gì | Thiết kế không giữ nhãn hiển thị | Nhận biết tên trường bằng thị giác và công nghệ hỗ trợ |
| Lỗi không chỉ vị trí | Không biết quay lại đâu để sửa | Nội dung lỗi hiện tại quá chung | Người dùng có tự tìm và sửa đúng trường không |
| Chưa định nghĩa gửi chậm hoặc lỗi mạng | Gửi lại, bỏ cuộc, không biết kết quả | Thiếu trạng thái trong đặc tả | Cách hệ thống phân biệt đang gửi, chưa rõ kết quả, thất bại và thành công |

**Năm tiêu chí có thể bắt đầu từ:**

- Mỗi buổi có trạng thái bằng chữ, không yêu cầu phân biệt màu để biết còn chỗ.
- Tên trường còn nhận biết được khi đã có dữ liệu; điều khiển có tên có ý nghĩa với cách tương tác trong phạm vi kiểm thử.
- Khi thiếu thông tin, lỗi nêu trường và cách sửa; dữ liệu đúng được giữ lại.
- Luồng cốt lõi thao tác được bằng bàn phím, có vị trí thao tác rõ và không bị kẹt.
- Khi gửi, người dùng nhận biết trạng thái; kết quả được truyền đạt theo các cách tương tác đã chọn, không mất dữ liệu vì một lần lỗi và không bị dẫn đến gửi trùng ngoài ý muốn.

Tiêu chí cuối cần được tách thành các trường hợp kiểm thử cụ thể khi triển khai. Không đóng tiêu chí chỉ vì giao diện đã có một biểu tượng đang tải.

**Kế hoạch kiểm chứng:** rà soát cấu trúc, nhãn và trạng thái trên bản thiết kế ngay trong buổi làm việc; đưa kỹ thuật và QA vào để làm rõ hành vi còn thiếu. Trên bản triển khai, kiểm tra bàn phím, cấu hình công nghệ hỗ trợ đã chọn, tăng chữ và các nhánh gửi lỗi. Mời người có nhu cầu liên quan tham gia theo nhiệm vụ, chuẩn bị hình thức tham gia phù hợp và ghi rõ giới hạn của mẫu.

**Điều kiện chặn:** một đường thao tác bắt buộc không thể hoàn thành bằng cách tương tác trong phạm vi hỗ trợ; hoặc người dùng không nhận biết và không sửa được lỗi khiến nhiệm vụ bị chặn. PM chịu trách nhiệm điều kiện phát hành, thiết kế và kỹ thuật xử lý nguyên nhân, QA cùng người nghiên cứu cung cấp bằng chứng xác minh phù hợp. Phân công cụ thể theo tổ chức, không để “cả nhóm” là người duy nhất được ghi tên.

**Đo lường:** trong nghiên cứu, ghi số người hoàn thành độc lập trên tổng số người thử nhiệm vụ và ghi sự trợ giúp đã xảy ra. Bằng chứng định tính là quan sát về bước người dùng mất định hướng hoặc không chắc kết quả. Khi đo trên sản phẩm, định nghĩa rõ phiên và sự kiện xác nhận; không dùng tỷ lệ chung thay cho kiểm chứng nhu cầu chưa được đại diện.

</details>

## Câu hỏi tự kiểm tra

Bảy câu hỏi ngắn sau dùng để kiểm tra cách ra quyết định trong bất kỳ brief nào, không yêu cầu làm lại bốn tình huống trên.

1. Khả năng tiếp cận khác tính dễ sử dụng và thiết kế bao trùm thế nào; mô tả nhiệm vụ và rào cản cụ thể bằng cách nào?
2. Phát biểu nào là bằng chứng, phát biểu nào mới là giả thuyết?
3. Nhà thiết kế còn không gian khám phá phương án hay đã bị giao một giải pháp cố định?
4. Mỗi tiêu chí có hành vi quan sát được, phạm vi và người xác minh chưa?
5. Vì sao phải kiểm tra lỗi, phục hồi và kết quả thay vì chỉ kiểm tra luồng thành công?
6. Có người dùng liên quan tham gia, với sự đồng ý và điều kiện phù hợp không?
7. Điều gì xảy ra nếu ưu tiên chỉ theo số trung bình; nhóm cần bảo vệ người không thể hoàn thành thế nào?

Nếu chưa trả lời được, hãy sửa brief hoặc kế hoạch kiểm chứng trước khi thêm nhiều màn hình chi tiết.

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Khả năng tiếp cận nhấn mạnh loại bỏ rào cản cho các cách tương tác và đặc điểm khác nhau; tính dễ sử dụng xem hiệu quả, sai sót và nỗ lực; thiết kế bao trùm là cách chủ động đưa nhu cầu đa dạng vào quá trình tạo giải pháp. Cần nêu được nhiệm vụ có điểm đầu–cuối và rào cản trong tương tác, chẳng hạn chọn suất và biết kết quả nhưng xác nhận chỉ được thể hiện bằng thị giác. Gắn nhãn một nhóm “khó sử dụng” không chỉ ra điều nhóm sản phẩm cần sửa.
2. Bằng chứng là hành vi hoặc thuộc tính đã quan sát, có nguồn và phạm vi; giả thuyết là lời giải thích hoặc dự đoán còn cần kiểm chứng. Tách chúng giúp tránh ưu tiên theo một suy đoán được viết như sự thật.
3. Nhà thiết kế còn không gian khám phá khi brief nêu công việc, rào cản, kết quả và ràng buộc đã xác nhận, thay vì bắt buộc thêm một nút hoặc một màn hình cụ thể. Có thể giữ nhiều phương án để chọn bằng bằng chứng.
4. Một tiêu chí cần điều kiện, hành động, kết quả quan sát, cấu hình/phạm vi và người xác minh. “Thân thiện” không đủ vì các vai trò có thể đánh giá theo cách khác nhau mà không chứng minh được điều gì.
5. Phải bao gồm lỗi nhập, lỗi hệ thống, chưa rõ kết quả và đường phục hồi phù hợp. Nếu chỉ thử thành công, người dùng có thể bị mất dữ liệu hoặc tạo đăng ký trùng ngay khi một yêu cầu lỗi.
6. Chọn người có cách tương tác liên quan, hỏi điều chỉnh cần thiết để họ tham gia, giải thích phạm vi ghi nhận và quyền dừng. Không đòi thông tin sức khỏe không cần thiết; sự tham gia có ý nghĩa khác với chỉ mời cho đủ danh sách.
7. Ưu tiên trước hết xem mức chặn nhiệm vụ và khả năng phục hồi, rồi mới kết hợp tần suất, chi phí và lợi ích. Một tỷ lệ chung tốt không xóa rào cản của nhóm ít người; cân nhắc sửa, giảm phạm vi và kiểm tra lại thay vì dùng số trung bình để đóng vấn đề.

</details>

## Checklist nghiệm thu

- [ ] Brief ghi nhiệm vụ đầu–cuối và ít nhất một rào cản cụ thể, không quy năng lực cho tuổi hoặc tình trạng khuyết tật.
- [ ] Ma trận tách quan sát đã có nguồn khỏi giả thuyết cần kiểm chứng; các nhu cầu chưa được đại diện được nêu rõ.
- [ ] PM, thiết kế, kỹ thuật và QA có phần việc rõ; mỗi rào cản chặn có một người theo dõi cùng điều kiện đóng.
- [ ] Phương án chọn lựa không chỉ dựa màu và không bắt buộc kéo thả; đường tương đương dùng cùng dữ liệu và đủ chức năng.
- [ ] Gói bàn giao mô tả tên trường, thứ tự thao tác, vị trí thao tác, thông báo lỗi và trạng thái kết quả chứ không chỉ có ảnh màn hình.
- [ ] Các nhánh hết chỗ, nhập sai, lỗi đã xác định và chưa rõ kết quả có tiêu chí riêng; dữ liệu đúng trong phiên được giữ và không tạo trùng ngoài ý muốn.
- [ ] Kế hoạch chỉ rõ bản dựng, cấu hình bàn phím, công nghệ hỗ trợ và cỡ chữ; phân biệt kiểm tra được trên mẫu với kiểm tra cần bản chạy.
- [ ] Nghiên cứu có nhiệm vụ không chỉ thao tác, người có nhu cầu liên quan và điều kiện tham gia phù hợp; trợ giúp được ghi riêng khỏi hoàn thành độc lập.
- [ ] Báo cáo nêu số đếm, mẫu số, giới hạn và nhóm giao nhau; không thu thập hay suy đoán thông tin nhạy cảm chỉ để phân nhóm số liệu.
- [ ] Quyết định phát hành dẫn đến bằng chứng đã xử lý rào cản chặn hoặc giảm phạm vi thực sự; có chủ sở hữu theo dõi phản hồi và kiểm tra hồi quy sau sửa.

## Kết luận

Phối hợp tốt về khả năng tiếp cận bắt đầu từ một cách đặt vấn đề rõ: ai cần hoàn thành công việc gì, rào cản nào đang loại họ ra và nhóm cần bằng chứng nào để quyết định. PM kết nối nhu cầu đó với phạm vi, thứ tự ưu tiên, lộ trình và điều kiện ra mắt; nhà thiết kế chuyển nhu cầu thành phương án; kỹ thuật, QA và người dùng giúp xác minh hành vi thực tế.

Giá trị không nằm ở việc gắn thêm một nhãn “bao trùm” vào bản thiết kế. Giá trị nằm ở những người có thể tự hoàn thành nhiệm vụ, hiểu điều gì đang xảy ra và phục hồi khi gặp lỗi, trong nhiều cách tương tác và hoàn cảnh sử dụng khác nhau.

## Tài liệu tham khảo

1. [W3C — Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/)
   Tra tiêu chí về sử dụng màu, bàn phím, nhãn, thông báo lỗi và trạng thái để cùng thiết kế, kỹ thuật chuyển nhu cầu thành điều kiện kiểm tra. Bộ tiêu chí minh họa trong bài không thay thế đánh giá tuân thủ toàn bộ tiêu chuẩn.
2. [W3C WAI — Planning and Policies Overview](https://www.w3.org/WAI/planning/)
   Tra các tài liệu về lập kế hoạch, phân vai và quản lý khả năng tiếp cận xuyên suốt dự án để xác định trách nhiệm thay vì giao riêng cho thiết kế ở cuối quy trình.
3. [W3C WAI — Involving Users in Evaluating Web Accessibility](https://www.w3.org/WAI/test-evaluate/involving-users/)
   Tra cách kết hợp đánh giá với người dùng và đánh giá theo tiêu chuẩn, cùng lưu ý khi tổ chức nghiên cứu và diễn giải kết quả trong phạm vi mẫu.
